import random
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from lineup_cards import services
from lineup_cards.models import Attribute, Card, CardType, CardTypeAttribute, CardValue, Category, Deck, Tag

# (key, name, type, unit, lower label, higher label); get_or_create: an attribute that exists is left alone
ATTRIBUTES = [
    ("club_goals", "Kulüpte atılan gol", "number", "gol", "daha az gol", "daha çok gol"),
    ("birth_date", "Doğum tarihi", "date", "", "daha yaşlı", "daha genç"),
    ("population", "Nüfus", "number", "kişi", "daha az nüfuslu", "daha kalabalık"),
    ("area", "Yüzölçümü", "number", "km²", "daha küçük", "daha büyük"),
]
TYPES = {
    "demo_player": ("Demo oyuncu", "⚽", ["club_goals", "birth_date"]),
    "demo_city": ("Demo şehir", "🏙️", ["population", "area"]),
}
# type, category path, deck name, price (None = the general price)
DECKS = [
    ("demo_player", ["Futbol", "Galatasaray"], "Galatasaray 1", 0),
    ("demo_player", ["Futbol", "Galatasaray"], "Galatasaray 2", None),
    ("demo_player", ["Futbol", "Fenerbahçe"], "Fenerbahçe 1", None),
    ("demo_player", ["Futbol", "Fenerbahçe"], "Fenerbahçe 2", None),
    ("demo_city", ["Coğrafya", "Şehirler"], "Şehirler 1", 0),
    ("demo_city", ["Coğrafya", "Şehirler"], "Şehirler 2", 10),
]
EMOJI = {"Futbol": "⚽", "Coğrafya": "🗺️"}
PREFIX = "demo:"


class Command(BaseCommand):
    help = (
        "Line Up demo catalog for tests: 2 categories with 6 decks of 12 cards. Names are made up and values are small "
        "numbers on purpose (never facts about real things); everything is flagged is_demo and stays out of the daily "
        "puzzle. Idempotent. --purge deletes every demo card, deck and (empty) demo category instead."
    )

    def add_arguments(self, parser):
        parser.add_argument("--purge", action="store_true", help="Delete all demo cards, decks and categories")

    @transaction.atomic
    def handle(self, *args, purge=False, **options):
        if purge:
            self._purge()
            return
        attributes = {}
        for key, name, value_type, unit, lower, higher in ATTRIBUTES:
            attributes[key], _ = Attribute.objects.get_or_create(key=key, defaults={
                "name": name, "value_type": value_type, "unit": unit, "lower_label": lower, "higher_label": higher})
        types = {}
        for key, (name, emoji, keys) in TYPES.items():
            types[key], _ = CardType.objects.get_or_create(key=key, defaults={"name": name, "emoji": emoji})
            for order, a in enumerate(keys):
                CardTypeAttribute.objects.get_or_create(card_type=types[key], attribute=attributes[a],
                                                        defaults={"is_required": True, "order": order})
        per_type = {key: [d for d in DECKS if d[0] == key] for key in TYPES}
        for type_key, decks in per_type.items():
            for index, (_, path, name, price) in enumerate(decks):
                self._deck(types[type_key], [attributes[a] for a in TYPES[type_key][2]], path, name, price, index,
                           len(decks))
        self.stdout.write(self.style.SUCCESS(f"Demo catalog ready: {len(DECKS)} decks of {Deck.SIZE} cards (is_demo)."))

    def _deck(self, card_type, attributes, path, name, price, index, decks):
        category = None
        for order, part in enumerate(path):
            slug = "demo-" + "-".join(self._slug(p) for p in path[:order + 1])
            category, _ = Category.objects.get_or_create(slug=slug, defaults={
                "name": part, "parent": category, "emoji": EMOJI.get(part, ""), "is_demo": True})
        slug = f"demo-{self._slug(name)}"
        deck, _ = Deck.objects.update_or_create(slug=slug, defaults={
            "category": category, "name": name, "order": index, "price": price, "is_demo": True})
        deck.attributes.set(attributes)
        rng = random.Random(slug)
        # values are unique over the type's decks: 1..12 for one deck, interleaved when there are several
        orders = [rng.sample(range(Deck.SIZE), Deck.SIZE) for _ in attributes]
        for i in range(Deck.SIZE):
            # the first cards of the two clubs' first decks are "the same person" (subject_key rule)
            subject = "demo-ortak" if i == 0 and name in ("Galatasaray 1", "Fenerbahçe 1") else ""
            card, _ = Card.objects.update_or_create(card_type=card_type, external_key=f"{PREFIX}{slug}:{i + 1}", defaults={
                "title": f"{name} · Kart {i + 1}", "subtitle": "test", "title_lang": "tr", "popularity": 60,
                "status": Card.Status.APPROVED, "is_demo": True, "deck": deck, "subject_key": subject})
            for attribute, order in zip(attributes, orders):
                n = order[i] * decks + index + 1
                value = {"number": None, "year": 1950 + n, "month": None, "day": None} \
                    if attribute.value_type == Attribute.ValueType.DATE \
                    else {"number": Decimal(n), "year": None, "month": None, "day": None}
                CardValue.objects.update_or_create(card=card, attribute=attribute, defaults=value)
        problems = services.publish_if_ready(deck)
        if problems:
            self.stdout.write(self.style.ERROR(f"{deck}: {' '.join(problems)}"))

    def _purge(self):
        cards, _ = Card.objects.filter(is_demo=True).delete()
        Deck.objects.filter(is_demo=True, cards__isnull=True).delete()
        while True:  # leaves first
            empty = Category.objects.filter(is_demo=True, children__isnull=True, decks__isnull=True)
            if not empty.delete()[0]:
                break
        CardType.objects.filter(key__in=TYPES, cards__isnull=True).delete()
        Tag.objects.filter(slug="demo", cards__isnull=True, children__isnull=True).delete()
        self.stdout.write(self.style.SUCCESS(f"Demo catalog deleted ({cards} card rows incl. values)."))

    @staticmethod
    def _slug(text):
        from django.utils.text import slugify

        return slugify(text.replace("ı", "i"))
