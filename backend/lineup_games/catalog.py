"""
The catalog as the game sees it: which decks are playable, which ones a user owns, what a chosen scope plays, and the
tree the client shows.

Runs are played on a *play category* (the 3rd level of the tree, decided 2026-12-10): all the user's owned decks
below it, mixed. Decks are bought one by one but never played alone. "Rastgele" picks a random play category (below
the chosen branch, or anywhere) and plays all its decks, paid ones too, or only the user's own decks ("Destelerim"). Owned = bought with jeton (DeckUnlock, for
good) or free (price 0). Inactive categories (and everything below) and inactive decks are left out.
"""

import secrets
from collections import defaultdict
from dataclasses import dataclass, field

from django.db.models import Count, Max

from billing import services as billing
from lineup_cards.models import Attribute, Card, CardValue, Category, Deck

from .engine import timeline
from .engine.allocate import Node, PoolCard
from .errors import GameConflict
from .models import DeckUnlock, Run

SPEND_DECK = "lineup.deck"
PLAY_LEVEL = 3  # main > group > play category > optional topic


@dataclass
class Catalog:
    """Every published deck that can be played now, with the attributes complete on it."""

    categories: dict = field(default_factory=dict)  # id -> Category
    decks: list[Deck] = field(default_factory=list)
    attributes: dict = field(default_factory=dict)  # deck id -> {attribute key: Attribute}

    def path(self, deck_or_category) -> list[Category]:
        """Categories from the root down."""
        pk = deck_or_category.category_id if isinstance(deck_or_category, Deck) else deck_or_category.pk
        found = []
        while pk is not None:
            category = self.categories[pk]
            found.append(category)
            pk = category.parent_id
        return found[::-1]

    def below(self, category: Category) -> list[Deck]:
        return [d for d in self.decks if category in self.path(d)]

    def play_category(self, deck: Deck) -> Category:
        return self.path(deck)[PLAY_LEVEL - 1]

    def play_categories(self, top: Category | None = None) -> list[Category]:
        """Play categories with decks (below `top`, or all), in tree order."""
        found = {}
        for deck in self.decks:
            if top is None or top in self.path(deck):
                category = self.play_category(deck)
                found[category.pk] = category
        return list(found.values())

    def common_attributes(self, decks: list[Deck]) -> dict[str, Attribute]:
        """What every one of the decks can be played with."""
        if not decks:
            return {}
        keys = set.intersection(*(set(self.attributes[d.pk]) for d in decks))
        return {k: a for k, a in self.attributes[decks[0].pk].items() if k in keys}


def load() -> Catalog:
    approved = Card.Status.APPROVED
    complete = set(Card.objects.filter(status=approved, deck__is_published=True).values_list("deck_id")
                   .annotate(n=Count("id")).filter(n=Deck.SIZE).values_list("deck_id", flat=True))
    decks = [d for d in Deck.objects.filter(pk__in=complete).prefetch_related("attributes")]
    valued = set(CardValue.objects.filter(card__deck__in=complete, card__status=approved)
                 .values_list("card__deck_id", "attribute_id").annotate(n=Count("id")).filter(n=Deck.SIZE)
                 .values_list("card__deck_id", "attribute_id"))
    catalog = Catalog(categories={c.pk: c for c in Category.objects.all()})
    for deck in decks:
        path = catalog.path(deck)
        if not deck.is_active or len(path) < PLAY_LEVEL or not all(c.is_active for c in path):
            continue
        attributes = {a.key: a for a in deck.attributes.all() if a.is_active and (deck.pk, a.pk) in valued}
        if attributes:
            catalog.decks.append(deck)
            catalog.attributes[deck.pk] = attributes
    return catalog


def deck_price(deck: Deck, default: int | None = None) -> int:
    if deck.price is not None:
        return deck.price
    return billing.coin_rate(SPEND_DECK) if default is None else default


def owned_ids(user, decks: list[Deck]) -> set:
    default = billing.coin_rate(SPEND_DECK)
    bought = set(DeckUnlock.objects.filter(user=user, deck__in=decks).values_list("deck_id", flat=True))
    return bought | {d.pk for d in decks if deck_price(d, default) == 0}


@dataclass
class Scope:
    """What a run draws from."""

    attribute: Attribute
    root: Node
    category: Category | None = None  # the chosen category (random: the branch it was chosen in, None = anywhere)
    play_category: Category | None = None
    random: bool = False
    owned_only: bool = False


def _tree(catalog: Catalog, decks: list[Deck], top: Category | None) -> Node:
    """The decks under their categories, from `top` down (None = the whole catalog)."""
    cards = defaultdict(list)
    rows = Card.objects.filter(deck__in=decks, status=Card.Status.APPROVED).values_list("deck_id", "pk", "subject_key")
    for deck_id, pk, subject in rows:
        cards[deck_id].append(PoolCard(str(pk), subject))

    def build(category: Category | None) -> Node:
        children = [build(c) for c in catalog.categories.values()
                    if c.parent_id == (category.pk if category else None) and any(c in catalog.path(d) for d in decks)]
        children += [Node(d.slug, cards=tuple(cards[d.pk])) for d in decks
                     if category is not None and d.category_id == category.pk]
        return Node(category.slug if category else "", children=tuple(children))

    return build(top)


def resolve(user, category_slug: str = "", deck_slug: str = "", attribute_key: str = "",
            random: bool = False, owned_only: bool = False) -> Scope:
    """The scope of a new run: a play category with the user's decks, or a random one (no category = anywhere)."""
    if deck_slug:
        raise GameConflict("Desteler tek başına oynanmaz; kategorisini seç.", code="deck_play_removed")
    catalog = load()
    category = None
    if category_slug:
        category = next((c for c in catalog.categories.values() if c.slug == category_slug and c.is_active), None)
        if category is None or not catalog.below(category):
            raise GameConflict("Böyle bir kategori yok.", code="unknown_category")
    if random or category is None:
        return _random(catalog, category, owned_ids(user, catalog.decks) if owned_only else None)
    if len(catalog.path(category)) != PLAY_LEVEL:
        raise GameConflict("Buradan oynanmaz; alt kategorilerden birini seç.", code="not_play_category")
    below = catalog.below(category)
    owned = owned_ids(user, below)
    usable = [d for d in below if d.pk in owned]
    if not usable:
        raise GameConflict("Bu kategoride desten yok; jetonla deste açabilir ya da rastgele oynayabilirsin.",
                           code="deck_locked")
    attributes = catalog.common_attributes(usable)
    if attribute_key and attribute_key not in attributes:
        raise GameConflict("Bu seçimde böyle bir parametre yok.", code="unknown_attribute")
    if not attributes:
        raise GameConflict("Bu destelerin ortak parametresi yok.", code="no_common_attribute")
    attribute = attributes[attribute_key] if attribute_key else secrets.choice(list(attributes.values()))
    return Scope(attribute, _tree(catalog, usable, category), category, category)


def _random(catalog: Catalog, top: Category | None, owned: set | None = None) -> Scope:
    """
    A random play category below `top` (None = anywhere; a play category itself = that one) with all its decks, or
    only the owned ones (`owned` = their ids), and a random common attribute.
    """
    choices = [(c, [d for d in catalog.below(c) if owned is None or d.pk in owned])
               for c in catalog.play_categories(top)]
    choices = [(c, decks) for c, decks in choices if decks and catalog.common_attributes(decks)]
    if not choices:
        if owned is not None:
            raise GameConflict("Burada henüz desten yok; tüm destelerle oynayabilirsin.", code="no_owned_decks")
        raise GameConflict("Oynamak için yeterli kart yok.", code="not_enough_cards")
    category, decks = secrets.choice(choices)
    attribute = secrets.choice(list(catalog.common_attributes(decks).values()))
    return Scope(attribute, _tree(catalog, decks, category), top, category, random=True, owned_only=owned is not None)


def _bests(user) -> dict:
    """(play category id or deck id) -> {mode: best score} of the user's own runs there (random ones included)."""
    rows = (Run.objects.filter(user=user, is_challenge=False, custom_deck__isnull=True)
            .exclude(scope_category__isnull=True, scope_deck__isnull=True, play_category__isnull=True)
            .order_by().values_list("mode", "scope_random", "play_category_id", "scope_category_id", "scope_deck_id")
            .annotate(best=Max("score")))
    found = defaultdict(dict)
    for mode, random, play_id, category_id, deck_id, best in rows:
        key = play_id if random else deck_id or category_id
        found[key][mode] = max(best, found[key].get(mode, 0))
    return found


def payload(user) -> dict:
    """
    The tree down to the play categories (3rd level). A play category lists every deck below it (topics flattened:
    `topic`), owned ones first; its `attributes` are common to the owned ones. Locked decks show their price.
    """
    catalog = load()
    owned = owned_ids(user, catalog.decks)
    bests = _bests(user)
    default = billing.coin_rate(SPEND_DECK)

    def attribute_rows(attributes) -> list[dict]:
        return [{"key": a.key, "name": a.name} for a in sorted(attributes.values(), key=lambda a: a.name)]

    def deck_row(deck: Deck) -> dict:
        path = catalog.path(deck)
        return {"slug": deck.slug, "name": deck.name, "cards": Deck.SIZE, "price": deck_price(deck, default),
                "owned": deck.pk in owned, "attributes": attribute_rows(catalog.attributes[deck.pk]),
                "topic": path[PLAY_LEVEL].name if len(path) > PLAY_LEVEL else "",
                "added": deck.created_at.date().isoformat(),
                "best": bests.get(deck.pk, {})}

    def category_row(category: Category, level: int) -> dict | None:
        below = catalog.below(category)
        if not below:
            return None
        usable = [d for d in below if d.pk in owned]
        playable = level == PLAY_LEVEL
        children = [] if playable else [category_row(c, level + 1) for c in catalog.categories.values()
                                        if c.parent_id == category.pk]
        return {"slug": category.slug, "name": category.name, "emoji": category.emoji, "level": level,
                "playable": playable, "decks_total": len(below), "decks_owned": len(usable),
                "attributes": attribute_rows(catalog.common_attributes(usable)) if playable else [],
                "best": bests.get(category.pk, {}),
                "children": [c for c in children if c],
                "decks": [deck_row(d) for d in sorted(below, key=lambda d: d.pk not in owned)] if playable else []}

    roots = [category_row(c, 1) for c in catalog.categories.values() if c.parent_id is None]
    return {"deck_size": timeline.deck_size(), "play_level": PLAY_LEVEL, "categories": [c for c in roots if c]}


_TR_ORDER = str.maketrans({"ç": "c\x7f", "ğ": "g\x7f", "ı": "h\x7f", "i": "i", "ö": "o\x7f", "ş": "s\x7f",
                           "ü": "u\x7f"})


def _tr_key(text: str) -> str:
    """Turkish alphabetical order (ç after c, ı before i, ...), case-insensitive."""
    return text.replace("I", "ı").replace("İ", "i").lower().translate(_TR_ORDER)


def deck_preview(user, slug: str) -> dict | None:
    """
    A deck in the store: its path, attributes, price and the 12 card titles (alphabetical, never in value order;
    values are revealed only by moves). None = not playable now.
    """
    catalog = load()
    deck = next((d for d in catalog.decks if d.slug == slug), None)
    if deck is None:
        return None
    titles = sorted(Card.objects.filter(deck=deck, status=Card.Status.APPROVED).values_list("title", flat=True),
                    key=_tr_key)
    return {"slug": deck.slug, "name": deck.name, "path": [c.name for c in catalog.path(deck)[:PLAY_LEVEL]],
            "price": deck_price(deck), "owned": deck.pk in owned_ids(user, [deck]),
            "attributes": [{"key": a.key, "name": a.name}
                           for a in sorted(catalog.attributes[deck.pk].values(), key=lambda a: a.name)],
            "cards": titles}
