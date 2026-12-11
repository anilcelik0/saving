"""
Loads back an xlsx written by `export_lineup_cards` (edited in Excel): decks, categories and cards in one transaction.

- "Desteler": decks by slug (created or updated: name, category path, attributes, price, order, active). Missing
  categories of the path are created. Decks not in the sheet are left alone.
- One sheet per card type (sheet name = type key): through the admin import pipeline (validate + upsert by external
  key / title). The deck column is authoritative (empty = out of its deck), so is status (empty = approved) and the
  "kaynak:<attribute>" columns. Rows deleted from the sheet never delete cards (reported only).
- Afterwards every touched deck is checked: published when complete (12 approved cards, values), unpublished if not.

Without --apply it is a preview: everything runs, then rolls back.
Example: docker compose exec web python manage.py import_lineup_cards lineup_cards_2026-12-11.xlsx --apply
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from openpyxl import load_workbook

from lineup_cards import importer, services
from lineup_cards.models import Attribute, Card, CardImport, CardType, CardValue, Category, Deck

from .export_lineup_cards import EXPORTS, INFO_COLUMNS, SOURCE_PREFIX

DECK_SHEET = "Desteler"
SKIP_SHEETS = {"açıklama"}
YES, NO = {"evet", "e", "1", "true", "yes", "x"}, {"hayır", "hayir", "h", "0", "false", "no", ""}


def _sheet_rows(sheet) -> list[dict]:
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        return []
    header = [str(h or "").strip().lower() for h in rows[0]]
    body = [r for r in rows[1:] if any(str(v).strip() for v in r if v is not None)]
    return [{h: (r[i] if i < len(r) else None) for i, h in enumerate(header) if h} for r in body]


def _text(value) -> str:
    return importer._text(value)


class Command(BaseCommand):
    help = ("export_lineup_cards ile alınıp düzenlenen xlsx'i geri yükler: desteler, kategoriler, kartlar. "
            "--apply olmadan önizlemedir (her şey geri alınır).")

    def add_arguments(self, parser):
        parser.add_argument("file", help="xlsx yolu; yalnızca dosya adı verilirse backend/exports/ içinde aranır")
        parser.add_argument("--apply", action="store_true", help="Değişiklikleri kaydet (yoksa önizleme)")
        parser.add_argument("--warnings", action="store_true", help="Kart uyarılarını tek tek yaz")

    def handle(self, *args, file, apply, warnings, **options):
        path = Path(file)
        if not path.exists() and (EXPORTS / file).exists():
            path = EXPORTS / file
        if not path.exists():
            raise CommandError(f"Dosya yok: {file}")
        book = load_workbook(path, read_only=True, data_only=True)
        self.show_warnings = warnings
        self.errors: list[str] = []
        self.touched_decks: set = set()

        with transaction.atomic():
            if DECK_SHEET in book.sheetnames:
                self._decks(_sheet_rows(book[DECK_SHEET]))
            types = {t.key: t for t in CardType.objects.all()}
            for name in book.sheetnames:
                if name == DECK_SHEET or name.lower() in SKIP_SHEETS:
                    continue
                card_type = types.get(name) or self._type_by_prefix(name, types)
                if card_type is not None:
                    self._cards(card_type, _sheet_rows(book[name]), path.name)
            if self.errors:
                transaction.set_rollback(True)
                raise CommandError(f"{len(self.errors)} hata, hiçbir şey kaydedilmedi:\n" + "\n".join(self.errors))
            self._publish()
            if not apply:
                transaction.set_rollback(True)
                self.stdout.write(self.style.WARNING("Önizleme: hiçbir şey kaydedilmedi. Kaydetmek için --apply."))
            else:
                self.stdout.write(self.style.SUCCESS("Kaydedildi."))

    def _type_by_prefix(self, name: str, types: dict) -> CardType | None:
        """Sheet names are cut at 31 characters."""
        found = [t for key, t in types.items() if len(name) == 31 and key.startswith(name)]
        if len(found) != 1:
            self.errors.append(f"Sayfa '{name}': böyle bir kart türü yok.")
            return None
        return found[0]

    # ------------------------------------------------------------ decks
    def _decks(self, rows: list[dict]) -> None:
        attributes = {a.key: a for a in Attribute.objects.all()}
        by_name = {}
        for a in attributes.values():
            by_name.setdefault(a.name.casefold(), []).append(a)
        created = 0
        seen = set()
        for number, row in enumerate(rows, start=2):
            where = f"Desteler satır {number}"
            slug = _text(row.get("slug"))
            if not slug:
                self.errors.append(f"{where}: slug boş.")
                continue
            if slug != slugify(slug):
                self.errors.append(f"{where}: slug yalnızca küçük harf, rakam ve tire olabilir: {slug}")
                continue
            if slug in seen:
                self.errors.append(f"{where}: {slug} iki kez var.")
                continue
            seen.add(slug)
            name = _text(row.get("ad"))
            path = [p.strip() for p in _text(row.get("kategori")).replace(">", "›").split("›") if p.strip()]
            if not name or not path:
                self.errors.append(f"{where} ({slug}): ad ve kategori gerekli.")
                continue
            chosen, unknown = [], []
            for token in (t.strip() for t in _text(row.get("parametreler")).split(",") if t.strip()):
                match = attributes.get(token) or (by_name.get(token.casefold(), [None])[0]
                                                  if len(by_name.get(token.casefold(), [])) == 1 else None)
                (chosen.append(match) if match else unknown.append(token))
            if unknown:
                self.errors.append(f"{where} ({slug}): böyle parametre yok: {', '.join(unknown)}")
                continue
            try:
                price_text = _text(row.get("fiyat"))
                price = None if price_text in ("", "varsayılan") else int(importer.parse_number(price_text))
                order_text = _text(row.get("sıra"))
                order = int(importer.parse_number(order_text)) if order_text else None
                if (price is not None and price < 0) or (order is not None and order < 0):
                    raise ValueError
            except ValueError:
                self.errors.append(f"{where} ({slug}): fiyat / sıra sıfır ya da pozitif tam sayı olmalı.")
                continue
            active = _text(row.get("aktif")).casefold()
            if active not in YES | NO:
                self.errors.append(f"{where} ({slug}): aktif evet ya da hayır olmalı: {active}")
                continue
            category = self._category(path, where)
            if category is None:
                continue

            deck = Deck.objects.filter(slug=slug).first()
            values = {"name": name, "category": category, "price": price,
                      "is_active": active in YES or (active == "" and (deck is None or deck.is_active))}
            if order is not None:
                values["order"] = order
            if deck is None:
                deck = Deck.objects.create(slug=slug, **values)
                created += 1
                changed = True
            else:
                changed = any(getattr(deck, k) != v for k, v in values.items())
                for k, v in values.items():
                    setattr(deck, k, v)
                if changed:
                    deck.save()
            if {a.pk for a in deck.attributes.all()} != {a.pk for a in chosen}:
                deck.attributes.set(chosen)
                changed = True
            if changed:
                self.touched_decks.add(deck.pk)
        self.stdout.write(f"Desteler: {len(rows)} satır, {created} yeni, {len(self.touched_decks) - created} değişti.")

    def _category(self, names: list[str], where: str) -> Category | None:
        """The category path (root first), created where missing."""
        parent = None
        for depth, name in enumerate(names):
            siblings = Category.objects.filter(parent=parent)
            match = [c for c in siblings if c.name.casefold() == name.casefold()]
            if len(match) > 1:
                self.errors.append(f"{where}: '{name}' adında birden çok kategori var.")
                return None
            if match:
                parent = match[0]
                continue
            if parent is not None and parent.decks.exists():
                self.errors.append(f"{where}: '{parent}' kategorisinde deste var, altına '{name}' eklenemez.")
                return None
            base = slugify(" ".join([*names[:depth], name]).replace("ı", "i")) or "kategori"
            slug, n = base, 2
            while Category.objects.filter(slug=slug).exists():
                slug, n = f"{base}-{n}", n + 1
            parent = Category.objects.create(name=name, slug=slug, parent=parent)
            self.stdout.write(f"  yeni kategori: {parent}")
        return parent

    # ------------------------------------------------------------ cards
    def _cards(self, card_type: CardType, raw_rows: list[dict], file_name: str) -> None:
        if not raw_rows:
            return
        sources = [k for k in raw_rows[0] if k.startswith(SOURCE_PREFIX)]
        side = [{k: r.get(k) for k in [*INFO_COLUMNS, *sources]} for r in raw_rows]
        clean = [{k: v for k, v in r.items() if k not in INFO_COLUMNS and not k.startswith(SOURCE_PREFIX)}
                 for r in raw_rows]
        results, file_warnings = importer.validate(card_type, clean)
        for row, extra in zip(results, side):
            status = _text(extra.get("status")).lower() or Card.Status.APPROVED
            if status not in Card.Status.values:
                row.errors.append(f"status approved, staging ya da rejected olmalı: {status}")
            extra["status"] = status
            unknown = [k[len(SOURCE_PREFIX):] for k in sources if _text(extra.get(k))
                       and not card_type.schema_attributes.filter(attribute__key=k[len(SOURCE_PREFIX):]).exists()]
            if unknown:
                row.errors.append(f"Kaynak sütunu türde olmayan nitelik için: {', '.join(unknown)}")
        bad = [r for r in results if r.errors]
        for r in bad:
            self.errors.append(f"{card_type.key} satır {r.number} ({r.data.get('title')}): {'; '.join(r.errors)}")
        if bad:
            return

        ids = [r.card_id for r in results if r.card_id]
        before = dict(Card.objects.filter(pk__in=ids).values_list("pk", "deck_id"))
        self.touched_decks |= {d for d in before.values() if d}
        rows = importer.to_json(results)
        counts = importer.apply(card_type, rows)
        CardImport.objects.create(
            card_type=card_type, file_name=file_name, status=CardImport.Status.APPLIED, rows=rows,
            file_warnings=file_warnings, summary=importer.summarize(results), result=counts, applied_at=timezone.now())

        cards = list(card_type.cards.select_related("deck").prefetch_related(*services.REVIEW_PREFETCH))
        by_key = {c.external_key: c for c in cards if c.external_key}
        by_title = {}
        for c in cards:
            by_title.setdefault(c.title.casefold(), []).append(c)
        decks = {d.slug: d for d in Deck.objects.all()}
        moved = status_changed = 0
        skipped = []
        in_file = set()
        for row, extra in zip(results, side):
            card = by_key.get(row.data["external_key"]) if row.data["external_key"] else \
                (by_title.get(row.data["title"].casefold()) or [None])[0]
            in_file.add(card.pk)
            deck = decks.get(row.data["deck"]) if row.data["deck"] else None
            target_deck = deck.pk if deck else None
            if card.deck_id != target_deck:
                card.deck = deck
                card.save(update_fields=["deck", "updated_at"])
            if card.pk in before and before[card.pk] != target_deck:
                moved += 1
            if deck:
                self.touched_decks.add(deck.pk)
            for key in sources:
                url = _text(extra.get(key))
                CardValue.objects.filter(card=card, attribute__key=key[len(SOURCE_PREFIX):]) \
                    .exclude(source_url=url).update(source_url=url)
            target = extra["status"]
            was = card.status
            _, refused = services.set_status([card], target)
            if refused:
                skipped.extend(refused)
            elif was != target and row.action == "unchanged":
                status_changed += 1

        summary = importer.summarize(results)
        not_in_file = sum(1 for c in cards if c.pk not in in_file)
        line = (f"{card_type.key}: {counts['created']} yeni, {counts['updated']} güncel, {summary['unchanged']} aynı"
                f"{f', {moved} deste değişti' if moved else ''}{f', {status_changed} durum değişti' if status_changed else ''}"
                f"{f'; dosyada olmayan {not_in_file} kart olduğu gibi kaldı' if not_in_file else ''}")
        self.stdout.write(line if not (counts["created"] or counts["updated"] or moved or status_changed)
                          else self.style.SUCCESS(line))
        for card, problems in skipped:
            self.stdout.write(self.style.ERROR(f"  onaylanamadı (onay bekliyor kaldı): {card.title}: "
                                               f"{' '.join(problems)}"))
        notes = file_warnings + [f"{r.data['title']}: {w}" for r in results
                                 if r.action in ("create", "update") for w in r.warnings]
        if notes and self.show_warnings:
            for note in notes:
                self.stdout.write(f"  uyarı: {note}")
        elif notes:
            self.stdout.write(f"  {len(notes)} uyarı (görmek için --warnings)")

    # ------------------------------------------------------------ publish
    def _publish(self) -> None:
        for deck in Deck.objects.filter(pk__in=self.touched_decks).select_related("category"):
            was = deck.is_published
            problems = services.publish_if_ready(deck)
            if problems and was:
                self.stdout.write(self.style.ERROR(f"  YAYINDAN KALKTI: {deck.slug}: {' '.join(problems)}"))
            elif problems:
                self.stdout.write(self.style.WARNING(f"  yayında değil: {deck.slug}: {' '.join(problems)}"))
            elif not was:
                self.stdout.write(self.style.SUCCESS(f"  yayına girdi: {deck.slug}"))
