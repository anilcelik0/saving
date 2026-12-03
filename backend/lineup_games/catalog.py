"""
The catalog as the game sees it: which decks are playable, which ones a user owns, what a chosen scope (mixed /
category / deck) plays, and the tree the client shows.

Owned = bought with jeton (DeckUnlock, for good) or free (price 0). Choosing a category or deck works on owned decks
only; mixed play is random over every playable deck, paid ones too.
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
    category: Category | None = None
    deck: Deck | None = None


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


def resolve(user, category_slug: str = "", deck_slug: str = "", attribute_key: str = "") -> Scope:
    """The scope of a new run. Mixed: a random attribute over every deck that has it."""
    catalog = load()
    category = deck = None
    if deck_slug:
        deck = next((d for d in catalog.decks if d.slug == deck_slug), None)
        if deck is None:
            raise GameConflict("Böyle bir deste yok.", code="unknown_deck")
        usable = [deck]
    elif category_slug:
        category = next((c for c in catalog.categories.values() if c.slug == category_slug), None)
        if category is None:
            raise GameConflict("Böyle bir kategori yok.", code="unknown_category")
        usable = catalog.below(category)
    else:
        return _mixed(catalog)
    owned = owned_ids(user, usable)
    usable = [d for d in usable if d.pk in owned]
    if not usable:
        raise GameConflict("Bu deste kilitli; jetonla açabilirsin." if deck else
                           "Bu kategoride desten yok; jetonla açabilirsin.", code="deck_locked")
    attributes = catalog.common_attributes(usable)
    if attribute_key and attribute_key not in attributes:
        raise GameConflict("Bu seçimde böyle bir parametre yok.", code="unknown_attribute")
    if not attributes:
        raise GameConflict("Bu kategorideki destelerin ortak parametresi yok; tek deste seç.", code="no_common_attribute")
    attribute = attributes[attribute_key] if attribute_key else secrets.choice(list(attributes.values()))
    top = catalog.categories[deck.category_id] if deck else category
    return Scope(attribute, _tree(catalog, usable, top), category, deck)


def _mixed(catalog: Catalog) -> Scope:
    by_key = defaultdict(list)
    for deck in catalog.decks:
        for key in catalog.attributes[deck.pk]:
            by_key[key].append(deck)
    if not by_key:
        raise GameConflict("Oynamak için yeterli kart yok.", code="not_enough_cards")
    key = secrets.choice(sorted(by_key))
    decks = by_key[key]
    return Scope(catalog.attributes[decks[0].pk][key], _tree(catalog, decks, None))


def _bests(user) -> dict:
    """(category id or deck id) -> {mode: best score} of the user's own runs on that scope."""
    rows = (Run.objects.filter(user=user, is_challenge=False, custom_deck__isnull=True)
            .exclude(scope_category__isnull=True, scope_deck__isnull=True)
            .order_by().values_list("mode", "scope_category_id", "scope_deck_id").annotate(best=Max("score")))
    found = defaultdict(dict)
    for mode, category_id, deck_id, best in rows:
        found[deck_id or category_id][mode] = best
    return found


def payload(user) -> dict:
    """
    The tree: categories (with their decks) and what can be played where. `attributes` of a category are common to the
    owned decks below it; locked decks show their price.
    """
    catalog = load()
    owned = owned_ids(user, catalog.decks)
    bests = _bests(user)
    default = billing.coin_rate(SPEND_DECK)

    def attribute_rows(attributes) -> list[dict]:
        return [{"key": a.key, "name": a.name} for a in sorted(attributes.values(), key=lambda a: a.name)]

    def deck_row(deck: Deck) -> dict:
        return {"slug": deck.slug, "name": deck.name, "cards": Deck.SIZE, "price": deck_price(deck, default),
                "owned": deck.pk in owned, "attributes": attribute_rows(catalog.attributes[deck.pk]),
                "best": bests.get(deck.pk, {})}

    def category_row(category: Category) -> dict | None:
        below = catalog.below(category)
        if not below:
            return None
        usable = [d for d in below if d.pk in owned]
        children = [category_row(c) for c in catalog.categories.values() if c.parent_id == category.pk]
        return {"slug": category.slug, "name": category.name, "emoji": category.emoji,
                "decks_total": len(below), "decks_owned": len(usable),
                "attributes": attribute_rows(catalog.common_attributes(usable)),
                "best": bests.get(category.pk, {}),
                "children": [c for c in children if c],
                "decks": [deck_row(d) for d in catalog.decks if d.category_id == category.pk]}

    roots = [category_row(c) for c in catalog.categories.values() if c.parent_id is None]
    return {"deck_size": timeline.deck_size(), "categories": [c for c in roots if c]}
