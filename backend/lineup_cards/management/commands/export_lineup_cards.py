"""
Exports Line Up cards with their values, decks and categories.

- xlsx (default): a "Desteler" sheet and one sheet per card type (the import columns: base keys + attribute keys +
  display field keys, a "kaynak:<attribute>" column per value source, plus deck name, category path and status).
  Edit it in Excel and load it back with `import_lineup_cards` (round trip).
- json: one file per card type in the dataset format of `lineup_cards/datasets/` (definition + decks + cards), so
  `load_lineup_sets` can load it back.

Read-only. Writes under backend/exports/ by default (git-ignored).
Example: docker compose exec web python manage.py export_lineup_cards --category Tarih --format json
"""

import json
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from lineup_cards.models import Attribute, Card, CardType, Category, Deck

EXPORTS = Path(__file__).resolve().parents[3] / "exports"
DECK_HEADERS = ["slug", "ad", "kategori", "parametreler", "fiyat", "sıra", "aktif", "kart", "yayında"]
SOURCE_PREFIX = "kaynak:"  # per-value source column: kaynak:<attribute key>
INFO_COLUMNS = ["deck_name", "category", "status"]  # status is read back; the other two are information only
STATUSES = {"approved": [Card.Status.APPROVED], "staging": [Card.Status.STAGING],
            "rejected": [Card.Status.REJECTED], "all": list(Card.Status)}


def _number(value: Decimal) -> int | float | str:
    """Plain JSON / Excel number: int when whole, else the shortest decimal."""
    value = value.normalize()
    if value == value.to_integral_value():
        return int(value)
    return float(value) if abs(value) < Decimal("1e15") else str(value)


def _date(year: int, month: int | None, day: int | None) -> str:
    """1453 / 1453-05 / 1453-05-29 (BC years negative): the importer reads it back with the same precision."""
    text = str(year)
    if month:
        text += f"-{month:02d}"
        if day:
            text += f"-{day:02d}"
    return text


def _category_path(category: Category, categories: dict) -> list[str]:
    names = []
    while category is not None:
        names.append(category.name)
        category = categories.get(category.parent_id)
    return names[::-1]


class Command(BaseCommand):
    help = ("Kartları değerleri, desteleri ve kategorileriyle dışa aktarır: xlsx (kart türü başına bir sayfa + "
            "Desteler) ya da json (kart türü başına bir dosya, datasets biçiminde). Veriyi değiştirmez.")

    def add_arguments(self, parser):
        parser.add_argument("--format", choices=["xlsx", "json"], default="xlsx")
        parser.add_argument("--status", choices=list(STATUSES), default="approved",
                            help="Kart durumu (varsayılan approved)")
        parser.add_argument("--category", action="append", default=[],
                            help="Kategori adı ya da slug'ı; altındaki her şey dahil (tekrarlanabilir)")
        parser.add_argument("--deck", action="append", default=[], help="Deste slug'ı (tekrarlanabilir)")
        parser.add_argument("--type", dest="types", action="append", default=[],
                            help="Kart türü anahtarı, ör. dinosaurs (tekrarlanabilir)")
        parser.add_argument("--no-deck", action="store_true", help="Destesi olmayan kartları da al")
        parser.add_argument("-o", "--output", help="Dosya (xlsx) ya da klasör (json); varsayılan backend/exports/")

    def handle(self, *args, **opts):
        categories = {c.pk: c for c in Category.objects.all()}
        cards = (Card.objects.filter(status__in=STATUSES[opts["status"]])
                 .select_related("card_type", "deck__category")
                 .prefetch_related("values__attribute", "tags")
                 .order_by("card_type__key", "deck__category__name", "deck__order", "deck__name", "title"))
        if not opts["no_deck"]:
            cards = cards.filter(deck__isnull=False)
        if opts["types"]:
            unknown = set(opts["types"]) - set(CardType.objects.filter(key__in=opts["types"]).values_list("key", flat=True))
            if unknown:
                raise CommandError(f"Böyle kart türü yok: {', '.join(sorted(unknown))}")
            cards = cards.filter(card_type__key__in=opts["types"])
        if opts["deck"]:
            cards = cards.filter(deck__slug__in=opts["deck"])
        if opts["category"]:
            cards = cards.filter(deck__category_id__in=self._subtree(opts["category"], categories))

        by_type = defaultdict(list)
        for card in cards:
            by_type[card.card_type].append(card)
        if not by_type:
            raise CommandError("Bu seçimde kart yok.")

        stamp = date.today().isoformat()
        if opts["format"] == "xlsx":
            path = Path(opts["output"]) if opts["output"] else EXPORTS / f"lineup_cards_{stamp}.xlsx"
            unfiltered = not (opts["types"] or opts["deck"] or opts["category"])
            self._xlsx(path, by_type, categories, every_deck=unfiltered)
            written = [path]
        else:
            folder = Path(opts["output"]) if opts["output"] else EXPORTS / f"lineup_cards_{stamp}"
            written = self._json(folder, by_type, categories)
        total = sum(len(c) for c in by_type.values())
        self.stdout.write(self.style.SUCCESS(f"{total} kart, {len(by_type)} kart türü yazıldı:"))
        for path in written:
            self.stdout.write(f"  {path}")

    # ------------------------------------------------------------ selection
    def _subtree(self, wanted: list[str], categories: dict) -> set:
        roots = [c for c in categories.values() if c.slug in wanted or c.name in wanted]
        missing = set(wanted) - {c.slug for c in roots} - {c.name for c in roots}
        if missing:
            raise CommandError(f"Böyle kategori yok: {', '.join(sorted(missing))}")
        children = defaultdict(list)
        for c in categories.values():
            children[c.parent_id].append(c.pk)
        found, stack = set(), [c.pk for c in roots]
        while stack:
            pk = stack.pop()
            found.add(pk)
            stack.extend(children[pk])
        return found

    # ------------------------------------------------------------ rows
    @staticmethod
    def _schema(card_type: CardType):
        attributes = [e.attribute for e in card_type.schema_attributes.select_related("attribute").order_by("order")]
        fields = list(card_type.fields.order_by("order"))
        return attributes, fields

    @staticmethod
    def _row(card: Card, attributes, fields, extra_attributes: list) -> dict:
        row = {"external_key": card.external_key, "title": card.title, "subtitle": card.subtitle,
               "title_lang": card.title_lang, "popularity": card.popularity,
               "deck": card.deck.slug if card.deck else "", "subject_key": card.subject_key,
               "tags": [t.name for t in card.tags.all()], "source_url": card.source_url}
        values = {v.attribute.key: v for v in card.values.all()}
        for attribute in [*attributes, *extra_attributes]:
            value = values.get(attribute.key)
            if value is None:
                continue
            row[attribute.key] = _number(value.number) if value.number is not None else \
                _date(value.year, value.month, value.day)
        for field in fields:
            if field.key in card.extra:
                row[field.key] = card.extra[field.key]
        sources = {k: v.source_url for k, v in values.items() if v.source_url}
        if sources:
            row["sources"] = sources
        return row

    @staticmethod
    def _extra_attributes(cards: list[Card], attributes) -> list:
        """Values whose attribute is not (or no longer) in the type's schema."""
        known = {a.key for a in attributes}
        found = {}
        for card in cards:
            for value in card.values.all():
                if value.attribute.key not in known:
                    found[value.attribute.key] = value.attribute
        return list(found.values())

    # ------------------------------------------------------------ json
    def _json(self, folder: Path, by_type: dict, categories: dict) -> list[Path]:
        folder.mkdir(parents=True, exist_ok=True)
        written = []
        for card_type, cards in by_type.items():
            attributes, fields = self._schema(card_type)
            extra = self._extra_attributes(cards, attributes)
            schema_required = {e.attribute_id: e.is_required for e in card_type.schema_attributes.all()}
            decks = {c.deck.pk: c.deck for c in cards if c.deck}
            data = {
                "card_type": card_type.key,
                "definition": {
                    "key": card_type.key, "name": card_type.name, "emoji": card_type.emoji,
                    "description": card_type.description,
                    "attributes": [{"key": a.key, "name": a.name, "value_type": a.value_type, "unit": a.unit,
                                    "decimal_places": a.decimal_places, "lower_label": a.lower_label,
                                    "higher_label": a.higher_label, "required": schema_required.get(a.pk, False)}
                                   for a in [*attributes, *extra]],
                    "fields": [{"key": f.key, "label": f.label, "required": f.is_required} for f in fields],
                },
                "decks": [{"key": d.slug, "name": d.name, "category": _category_path(d.category, categories),
                           "attributes": sorted(a.key for a in d.attributes.all()), "price": d.price}
                          for d in sorted(decks.values(), key=lambda d: (d.order, d.name))],
                "cards": [self._row(c, attributes, fields, extra) for c in cards],
            }
            path = folder / f"{card_type.key}.json"
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            written.append(path)
        return written

    # ------------------------------------------------------------ xlsx
    def _xlsx(self, path: Path, by_type: dict, categories: dict, every_deck: bool) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        book = Workbook()
        book.remove(book.active)
        bold = Font(bold=True)
        all_decks = {}
        for card_type, cards in by_type.items():
            attributes, fields = self._schema(card_type)
            extra = self._extra_attributes(cards, attributes)
            keys = ["external_key", "title", "subtitle", "title_lang", "popularity", "deck", "subject_key", "tags",
                    "source_url", *(a.key for a in [*attributes, *extra]), *(f.key for f in fields)]
            source_keys = [f"{SOURCE_PREFIX}{a.key}" for a in [*attributes, *extra]]
            headers = [*keys, *source_keys, *INFO_COLUMNS]
            date_columns = [i for i, a in enumerate([*attributes, *extra], start=10)
                            if a.value_type == Attribute.ValueType.DATE]
            sheet = book.create_sheet(card_type.key[:31])
            sheet.append(headers)
            for cell in sheet[1]:
                cell.font = bold
            for card in cards:
                row = self._row(card, attributes, fields, extra)
                row["tags"] = ", ".join(row["tags"])
                deck = card.deck
                if deck:
                    all_decks[deck.pk] = deck
                sources = row.get("sources", {})
                sheet.append([*(row.get(k, "") for k in keys), *(sources.get(k[len(SOURCE_PREFIX):], "")
                                                                  for k in source_keys),
                              deck.name if deck else "",
                              " › ".join(_category_path(deck.category, categories)) if deck else "", card.status])
            for column in date_columns:  # text, so Excel does not turn 1923-10 into a date
                for cell in sheet[get_column_letter(column)][1:]:
                    cell.number_format = "@"
            sheet.freeze_panes = "C2"
            for i, header in enumerate(headers, start=1):
                width = max(len(str(header)), *(len(str(c.value or "")) for c in sheet[get_column_letter(i)][1:200]))
                sheet.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 8), 50)

        if every_deck:
            all_decks = {d.pk: d for d in Deck.objects.prefetch_related("attributes")}
        sheet = book.create_sheet("Desteler", 0)
        sheet.append(DECK_HEADERS)
        grey = PatternFill("solid", fgColor="DDDDDD")
        for cell in sheet[1]:
            cell.font = bold
            if cell.value in ("kart", "yayında"):
                cell.fill = grey  # information only, not read back
        counts = defaultdict(int)
        for cards in by_type.values():
            for card in cards:
                if card.deck_id:
                    counts[card.deck_id] += 1
        for deck in sorted(all_decks.values(), key=lambda d: (_category_path(d.category, categories), d.order)):
            sheet.append([deck.slug, deck.name, " › ".join(_category_path(deck.category, categories)),
                          ", ".join(sorted(a.key for a in deck.attributes.all())),
                          deck.price if deck.price is not None else "", deck.order,
                          "evet" if deck.is_active else "hayır", counts[deck.pk],
                          "evet" if deck.is_published else "hayır"])
        for column, width in zip("ABCDEFGHI", [28, 30, 55, 40, 8, 6, 7, 6, 9]):
            sheet.column_dimensions[column].width = width
        sheet.freeze_panes = "A2"
        self._help(book.create_sheet("açıklama"), bold)
        book.save(path)

    @staticmethod
    def _help(sheet, bold) -> None:
        lines = [
            ("Geri yükleme", "python manage.py import_lineup_cards <dosya>  (önce önizler; --apply ile kaydeder)"),
            ("Desteler", "slug desteyi tanır (değiştirilirse yeni deste olur). kategori: Ana › Grup › Oyun kategorisi "
                         "› Konu; yoksa oluşturulur. parametreler: nitelik anahtarları, virgülle. fiyat boş = genel "
                         "fiyat, 0 = ücretsiz. aktif: evet / hayır. kart ve yayında yalnızca bilgi."),
            ("Kart sayfaları", "Sayfa adı = kart türü anahtarı. external_key kartı tanır (boşsa başlık). deck: deste "
                               "slug'ı; boş = kart desteden çıkar. status: approved / staging / rejected (boş = "
                               "approved). Satır silmek kartı silmez."),
            ("Değerler", "Tarih: 1453, 1453-05, 1453-05-29, MÖ için -1200. Sayı: 4479525 ya da 11891,5. "
                         "kaynak:<nitelik> o değerin kaynağı (boş = kartın kaynağı)."),
            ("Yayın", "İçe aktarmadan sonra her ilgili deste denetlenir: 12 onaylı kart ve her parametrede değer "
                      "varsa yayına girer, yoksa yayından kalkar."),
        ]
        for title, text in lines:
            sheet.append([title, text])
            sheet.cell(sheet.max_row, 1).font = bold
        sheet.column_dimensions["A"].width = 16
        sheet.column_dimensions["B"].width = 120
