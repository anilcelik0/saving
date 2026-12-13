"""Funds: savings pots with a goal (Acil durum, Tatil...). Each holds its own TRY and gold / currency, valued as an
estimate at the latest prices; money put in can leave an account (budget mirror)."""

import asyncio
from datetime import date
from decimal import Decimal

import flet as ft

from .form_kit import Chips, DateChips, QuickForm, big_amount, field, hero, inline_text, plain_input
from .invest import GREY, _account_chips, _chip_value, _number_preview, _qty, _safe_page_update, _section
from .theme import ACCENT, EXPENSE, INCOME, TRACK, card, grouped, icon_badge, muted
from .transactions import amount_preview
from .ui import FormError, confirm, fmt_date, fmt_money, fmt_number, guarded, parse_decimal, parse_money

FUND_COLOR = "#0F766E"
CASH = "TRY"


def progress_bar(pct) -> ft.ProgressBar:
    value = float(pct) / 100 if pct is not None else 0
    return ft.ProgressBar(value=value, bar_height=8, border_radius=4, color=ACCENT, bgcolor=TRACK)


def _target_text(f) -> str:
    if not f["target_amount"]:
        return "Hedef yok"
    text = f"Hedef {fmt_money(f['target_amount'])}"
    if f["target_date"]:
        text += f" · {fmt_date(f['target_date'])}"
    return text


def fund_card(state, f, on_changed) -> ft.Container:
    """Compact fund summary: name, value / target, progress bar."""
    rows = [ft.Row([icon_badge(ft.Icons.SAVINGS, FUND_COLOR, size=36),
                    ft.Column([ft.Text(f["name"], weight=ft.FontWeight.W_600), muted(_target_text(f))],
                              spacing=0, expand=True),
                    ft.Text(fmt_money(f["value"]), weight=ft.FontWeight.W_700)], spacing=12)]
    if f["target_amount"]:
        rows += [progress_bar(f["progress_pct"]),
                 muted(f"%{fmt_number(f['progress_pct'], 0)} · kalan {fmt_money(f['remaining'])}"
                       + (f" · ayda {fmt_money(f['monthly_needed'])}" if f["monthly_needed"] else ""))]
    return card(ft.Column(rows, spacing=8), padding=14,
                on_click=lambda e: state.router.push(FundView(state, f["id"], on_changed).view))


class FundsScreen:
    """All funds with their total; add a new one from the app bar."""

    def __init__(self, state, on_changed=None):
        self.state = state
        self.page = state.page
        self.on_changed = on_changed
        self.body = ft.ListView(expand=True, padding=16, spacing=12)
        self.view = ft.View(
            route="/funds",
            appbar=ft.AppBar(title=ft.Text("Fonlarım"), actions=[
                ft.IconButton(ft.Icons.ADD, tooltip="Fon ekle",
                              on_click=lambda e: state.router.push(fund_form(state, None, self._changed)))]),
            controls=[self.body], padding=0,
        )
        self.page.run_task(guarded(self.page, self._load))

    async def _load(self):
        funds = await self.state.invest.funds.list()
        total = sum((Decimal(f["value"]) for f in funds), Decimal(0))
        rows = [card(ft.Column([
            muted("Fonlardaki toplam (tahmini)", size=13),
            ft.Text(fmt_money(total), size=28, weight=ft.FontWeight.W_700),
            muted("Fonlar yatırımlarınızdan ayrı tutulur; altın / döviz güncel alış fiyatıyla tahmin edilir.", size=12),
        ], spacing=6))]
        rows += [fund_card(self.state, f, self._changed) for f in funds] or [
            card(muted("Fon yok. Sağ üstteki + ile bir fon ekleyin (ör. Tatil, Telefon)."))]
        self.body.controls = rows
        self.page.update()

    async def _changed(self):
        await self._load()
        if self.on_changed:
            await self.on_changed()


class FundView:
    """One fund: value, goal progress, contents (TRY + assets), add / take out, history."""

    def __init__(self, state, fund_id, on_changed):
        self.state = state
        self.page = state.page
        self.id = fund_id
        self.on_changed = on_changed
        self.f = None
        self.title = ft.Text("Fon")
        self.body = ft.ListView(expand=True, padding=16, spacing=12)
        self.view = ft.View(
            route="/fund",
            appbar=ft.AppBar(title=self.title, actions=[
                ft.IconButton(ft.Icons.EDIT, tooltip="Düzenle", on_click=lambda e: self._edit()),
                ft.IconButton(ft.Icons.DELETE, tooltip="Sil", on_click=lambda e: confirm(
                    self.page, "Fon ve tüm kayıtları silinecek. Bütçeye yazılan para hareketleri de silinir.",
                    self._delete)),
            ]),
            controls=[self.body], padding=0,
        )
        self.page.run_task(guarded(self.page, self._load))

    async def _load(self):
        invest = self.state.invest
        self.f, entries, self.assets = await asyncio.gather(
            invest.funds.get(self.id), invest.fund_entries.list(fund=self.id, page_size=200), invest.assets())
        f = self.f
        self.title.value = f["name"]
        head = [muted("Fon değeri (tahmini)", size=13), ft.Text(fmt_money(f["value"]), size=28, weight=ft.FontWeight.W_700),
                muted(_target_text(f), size=13)]
        if f["target_amount"]:
            head += [progress_bar(f["progress_pct"]), ft.Text(
                f"%{fmt_number(f['progress_pct'], 0)} tamamlandı · kalan {fmt_money(f['remaining'])}",
                weight=ft.FontWeight.W_600)]
            if f["monthly_needed"]:
                head.append(muted(f"Hedef tarihe yetişmek için ayda {fmt_money(f['monthly_needed'])} eklemelisiniz.",
                                  size=12))
        if f["note"]:
            head.append(muted(f["note"], size=12))
        contents = [ft.ListTile(leading=icon_badge(ft.Icons.PAYMENTS, "#0F766E", size=36), title=ft.Text("Nakit (TL)"),
                                trailing=ft.Text(fmt_money(f["cash"]), weight=ft.FontWeight.W_600))]
        for h in f["holdings"]:
            price = f"{fmt_money(h['price'])} / {h['asset']['unit']}" if h["price"] else "fiyat yok"
            contents.append(ft.ListTile(
                leading=icon_badge(ft.Icons.SAVINGS, "#B45309", size=36), title=ft.Text(h["asset"]["name"]),
                subtitle=ft.Text(f"{_qty(h['quantity'], h['asset'])} · {price}", color=GREY),
                trailing=ft.Text(fmt_money(h["value"]) if h["value"] else "—", weight=ft.FontWeight.W_600)))
        buttons = ft.Row([
            ft.FilledButton("Ekle", icon=ft.Icons.ADD, on_click=lambda e: self._entry("add")),
            ft.OutlinedButton("Çıkar", icon=ft.Icons.REMOVE, on_click=lambda e: self._entry("remove")),
        ], wrap=True)
        tiles = [self._entry_tile(e) for e in entries["results"]]
        self.body.controls = [card(ft.Column(head, spacing=8)), buttons, _section("İçindekiler"), *grouped(contents),
                              _section("Hareketler"), *grouped(tiles, card(muted("Henüz hareket yok.")))]
        self.page.update()

    def _entry_tile(self, e):
        add = e["direction"] == "add"
        sub = [fmt_date(e["date"])]
        if e["asset_info"] and e["amount"]:
            sub.append(f"{fmt_money(e['amount'])} {'ödendi' if add else 'alındı'}")
        if e["account"]:
            sub.append(self.state.account_name(e["account"]))
        if e["note"]:
            sub.append(e["note"])
        amount = fmt_money(e["amount"]) if not e["asset_info"] else _qty(e["quantity"], e["asset_info"])
        return ft.ListTile(
            leading=ft.Icon(ft.Icons.ADD if add else ft.Icons.REMOVE, color=INCOME if add else EXPENSE),
            title=ft.Text(("Eklendi: " if add else "Çıkarıldı: ") + (e["asset_info"]["name"] if e["asset_info"] else "TL")),
            subtitle=ft.Text(" · ".join(sub), color=GREY),
            trailing=ft.Text(("+ " if add else "− ") + amount, weight=ft.FontWeight.W_600,
                             color=INCOME if add else EXPENSE),
            on_click=lambda ev: self.state.router.push(
                fund_entry_form(self.state, self.f, self.assets, e["direction"], e, self._changed)),
        )

    def _entry(self, direction):
        self.state.router.push(fund_entry_form(self.state, self.f, self.assets, direction, None, self._changed))

    def _edit(self):
        if self.f:
            self.state.router.push(fund_form(self.state, self.f, self._changed))

    async def _changed(self):
        await self._load()
        await self.on_changed()

    async def _delete(self):
        await self.state.invest.funds.delete(self.id)
        self.state.router.pop()
        await self.on_changed()


def fund_form(state, f: dict | None, on_saved) -> ft.View:
    """Name, target amount, optional target date and note."""
    page = state.page
    is_edit = bool(f)
    f = f or {}
    target = big_amount(f.get("target_amount"), on_change=lambda e: refresh())
    name = inline_text(f.get("name"), hint="Ad (ör. Tatil fonu)")
    target_date = DateChips(page, f.get("target_date"), optional=True, shortcuts=False)
    note = plain_input(f.get("note"), hint="Not (isteğe bağlı)")

    def refresh():
        shown = amount_preview(target.value)
        form.set_action("Kaydet" if is_edit else (f"{shown} hedefli fon ekle" if shown else "Fonu ekle"))
        _safe_page_update(page)

    async def save():
        if not (name.value or "").strip():
            raise FormError("Ad gerekli.")
        payload = {"name": name.value.strip(), "note": note.value or "", "target_date": target_date.iso,
                   "target_amount": parse_money(target.value) if (target.value or "").strip() else None}
        if is_edit:
            await state.invest.funds.update(f["id"], payload)
        else:
            await state.invest.funds.create(payload)
        state.router.pop()
        await on_saved()

    form = QuickForm(state, "/fund-form", [
        hero("Hedef tutar", target, name),
        field("Hedef tarih (isteğe bağlı)", target_date.control),
        note,
        muted("Hedef tarih verirseniz ayda ne kadar eklemeniz gerektiği hesaplanır.", size=12),
    ], on_save=save, title="Fonu düzenle" if is_edit else "Yeni fon")
    refresh()
    return form.view


def fund_entry_form(state, f, assets, direction, entry: dict | None, on_saved) -> ft.View:
    """Put TRY or a catalog asset into the fund / take it out; the TRY amount may leave / reach an account."""
    page = state.page
    entry = entry or {}
    add = direction == "add"
    title = "Fona ekle" if add else "Fondan çıkar"
    what = Chips([(CASH, "TL"), *[(a["code"], a["name"]) for a in assets]],
                 (entry.get("asset_info") or {}).get("code") or CASH, on_change=lambda v: refresh())
    amount = big_amount(entry.get("amount"), on_change=lambda e: refresh())
    quantity = plain_input(fmt_number(entry["quantity"], 6) if entry.get("quantity") else "", hint="Miktar",
                           number=True)
    quantity.on_change = lambda e: refresh()
    quantity_field = field("Miktar", quantity)
    paid_hint = muted("", size=12)
    on = DateChips(page, entry.get("date") or date.today())
    account = _account_chips(state, "Hesap seçilmesin", entry.get("account"))
    note = plain_input(entry.get("note"), hint="Not (isteğe bağlı)")
    question = "Para hangi hesaptan çıktı?" if add else "Para hangi hesaba geldi?"
    account_hint = ("Hesap seçerseniz TL tutarı o hesaptan düşülür." if add
                    else "Hesap seçerseniz TL tutarı o hesaba gelir olarak eklenir.")
    amount_label = ft.Text("", size=13, color=GREY)

    def asset():
        return next((a for a in assets if a["code"] == what.value), None)

    def refresh():
        a = asset()
        quantity_field.visible = a is not None
        if a is None:
            amount_label.value = "Tutar"
            paid_hint.value = ""
            shown = amount_preview(amount.value)
            form.set_action(f"{shown} · {title}" if shown else title)
        else:
            amount_label.value = "Ödenen TL (isteğe bağlı)" if add else "Alınan TL (isteğe bağlı)"
            paid_hint.value = f"Miktar {a['unit']} cinsinden. TL tutarı yalnız hesaba yansıtmak için gerekir."
            qty = _number_preview(quantity.value, a["quantity_decimals"])
            form.set_action(f"{fmt_number(qty, a['quantity_decimals'])} {a['unit']} · {title}" if qty else title)
        _safe_page_update(page)

    async def save():
        a = asset()
        payload = {"fund": f["id"], "direction": direction, "date": on.iso, "note": note.value or "",
                   "account": _chip_value(account), "asset": a["code"] if a else None,
                   "amount": parse_money(amount.value) if (amount.value or "").strip() else None}
        if a is not None:
            payload["quantity"] = parse_decimal(quantity.value, "Miktar", a["quantity_decimals"])
        elif not payload["amount"]:
            raise FormError("Tutar girin.")
        if entry:
            await state.invest.fund_entries.update(entry["id"], payload)
        else:
            await state.invest.fund_entries.create(payload)
        state.router.pop()
        await on_saved()

    async def delete():
        await state.invest.fund_entries.delete(entry["id"])
        state.router.pop()
        await on_saved()

    form = QuickForm(state, "/fund-entry", [
        field("Ne?", what.control),
        quantity_field,
        hero("Tutar", amount, amount_label),
        paid_hint,
        field("Tarih", on.control),
        field(question, ft.Column([account.control, muted(account_hint, size=12)], spacing=8)),
        note,
    ], on_save=save, title=title, on_delete=delete if entry else None,
        delete_message="Kayıt silinecek. Bütçeye yazılan para hareketi de silinir.")
    refresh()
    return form.view
