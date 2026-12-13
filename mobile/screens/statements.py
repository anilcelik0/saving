import asyncio
from collections import defaultdict
from datetime import date
from decimal import Decimal

import flet as ft

from .choices import label
from .transactions import account_options, category_options
from .theme import (ACCENT, CARD, CHART, EXPENSE, INCOME, MUTED, card, dot, donut, grouped, grouped_bars, icon_badge,
                    muted, section)
from .ui import FormError, confirm, dropdown, dropdown_value, empty_text, fmt_date, fmt_money, guarded, toast

GENERIC_WARNING = "Banka ya da tablo başlığı tanınamadı; satırlar otomatik algılandı. Satırları kontrol edin."
STATUSES = [("pending", "Sırada"), ("parsing", "Okunuyor"), ("ready", "Onay bekliyor"),
            ("failed", "Hata"), ("imported", "Aktarıldı")]
TYPES = [("account", "Hesap ekstresi"), ("card", "Kart ekstresi")]
SKIP_REASONS = {
    "duplicate": "Daha önce aktarılmış",
    "card_payment": "Kart borcu ödemesi (aktarılmaz)",
    "transfer": "Kendi hesabına virman",
    "investment": "Yatırım / mevduat hareketi",
    "user": "Aktarılmayacak",
}
POLL_SECONDS, POLL_LIMIT = 1.5, 60
CHART_SLICES = 6  # largest categories on the ring; the rest is "Diğer"
EXCEL_HINT = ("İpucu: bankanızın internet / mobil şubesinden ekstreyi Excel (.xlsx) olarak indirip yüklerseniz "
              "genellikle daha güvenilir okunur.")


def _warnings(line) -> list:
    return [f for f in line.get("flags") or [] if f["level"] == "warn"]


class StatementsScreen:
    """More > Statements: uploaded statements + upload button."""

    def __init__(self, state):
        self.state = state
        self.page = state.page
        self.picker = ft.FilePicker()
        self.list = ft.ListView(expand=True, padding=16, spacing=12)
        self.view = ft.View(
            route="/statements",
            appbar=ft.AppBar(title=ft.Text("Ekstreler")),
            floating_action_button=ft.FloatingActionButton(icon=ft.Icons.UPLOAD_FILE, on_click=lambda e: self._upload_dialog()),
            controls=[self.list],
        )
        self.view.data = self  # refreshed after every change (AppState.data_changed)
        self.page.run_task(self.refresh)

    async def refresh(self):
        await guarded(self.page, self._fetch)()

    async def _fetch(self):
        items = (await self.state.budget.statements.list(page_size=50))["results"]
        self.list.controls = grouped([self._tile(s) for s in items]) or [
            empty_text("Henüz ekstre yüklenmedi. PDF veya Excel hesap/kart ekstresi yükleyebilirsiniz.")
        ]
        self.page.update()

    def _tile(self, s):
        parts = [label(STATUSES, s["status"])]
        if s["bank"]:
            parts.append(f"{s['bank_label']} · {label(TYPES, s['statement_type'])}")
        if s["period_start"]:
            parts.append(f"{fmt_date(s['period_start'])} - {fmt_date(s['period_end'])}")
        if s["status"] == "imported":
            parts.append(f"{s['imported_count']} aktarıldı, {s['matched_count']} eşleşti, {s['cancelled_count']} iade")
        if s["exclude_from_balance"]:
            parts.append("Bakiyeye dahil değil")
        if s["error"]:
            parts.append(s["error"])
        if s.get("check_status") == "mismatch":
            parts.append("Toplam tutmuyor, kontrol edin")
        parts.append(self.state.account_name(s["account"]))
        return ft.ListTile(
            leading=icon_badge(ft.Icons.DESCRIPTION, "#DC2626" if s["status"] == "failed" else "#1D4ED8", size=36),
            title=ft.Text(s["original_name"], weight=ft.FontWeight.W_500, max_lines=1,
                          overflow=ft.TextOverflow.ELLIPSIS),
            subtitle=ft.Text(" · ".join(parts), color=EXPENSE if s["status"] == "failed" else None),
            trailing=ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Ekstre bilgilerini sil", on_click=lambda e: confirm(
                self.page, "Ekstre kaydı ve satırları silinecek. Aktarılmış harcamalar kalır.",
                lambda: self._delete(s))),
            on_click=lambda e: self.state.router.push(StatementReview(self.state, s["id"], on_done=self.refresh).view),
        )

    async def _delete(self, s):
        await self.state.budget.statements.delete(s["id"])
        await self.refresh()

    def _upload_dialog(self):
        upload_dialog(self.state, self.picker, self.refresh)


def upload_dialog(state, picker: ft.FilePicker, on_done):
    """Choose account + file, upload, then open the preview. Used by the statements list and the + menu."""
    page = state.page
    accounts = account_options(state)
    if not accounts:
        toast(page, "Önce Diğer > Hesaplar bölümünden bir hesap ekleyin.", error=True)
        return
    account = dropdown("Hangi hesaba aktarılsın?", accounts, accounts[0][0])
    hint = ft.Text("Kart ekstresindeki harcamalar, kartın bağlı olduğu banka hesabına gider olarak eklenir.",
                   size=12, color=MUTED)
    history_only = ft.Checkbox(
        label="Bu ekstre bakiyeden düşülmesin (eski ekstre, sadece rapor için)", value=False,
    )

    async def pick_and_upload():
        files = await picker.pick_files(
            dialog_title="Ekstre seç", file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["pdf", "xlsx"], with_data=True,
        )
        if not files:
            return
        f = files[0]
        if not f.bytes:
            raise FormError("Dosya okunamadı.")
        page.pop_dialog()
        statement = await state.budget.statements.upload(
            account.value, f.name, f.bytes, exclude_from_balance=bool(history_only.value)
        )
        state.remember_statement_file(statement["id"], f.name, f.bytes)  # device memory only, for "Sorun bildir"
        state.router.push(StatementReview(state, statement["id"], on_done=on_done).view)

    page.show_dialog(
        ft.AlertDialog(
            title=ft.Text("Ekstre yükle"),
            content=ft.Column([account, hint, history_only], tight=True),
            actions=[
                ft.TextButton("Vazgeç", on_click=lambda e: page.pop_dialog()),
                ft.FilledButton("Dosya seç", on_click=guarded(page, pick_and_upload)),
            ],
        )
    )


class StatementReview:
    """Waits for parsing, then shows preview lines: include/exclude, category, match; confirm imports."""

    def __init__(self, state, statement_id, on_done):
        self.state = state
        self.page = state.page
        self.statement_id = statement_id
        self.on_done = on_done
        self.statement = None
        self.lines: list = []
        self.header = ft.Text("Ekstre okunuyor...")
        self.check_text = ft.Text("", size=13, visible=False)  # reader's self-check against the statement totals
        self.check_list = ft.Column(spacing=0, visible=False)  # every check: expected vs read
        self.excel_hint = ft.Text(EXCEL_HINT, size=12, color=MUTED, visible=False)
        self.only_flagged = ft.Switch(label="Yalnızca kontrol gereken satırlar", value=False, visible=False,
                                      on_change=lambda e: self._render())
        self.mode = "chart"  # chart | lines
        self.category_filter = None  # (category id, name) chosen on the chart
        self.tabs = ft.Container(visible=False, padding=ft.Padding.only(top=8))
        self.list = ft.ListView(expand=True, spacing=12, padding=ft.Padding.symmetric(horizontal=16, vertical=8))
        self.confirm_button = ft.FilledButton("Aktar", visible=False, on_click=guarded(self.page, self._confirm))
        self.delete_after = ft.Checkbox(
            label="Aktardıktan sonra ekstre bilgilerini sil (harcamalar kalır)", value=True, visible=False,
        )
        report = lambda e: state.open_report("statement", related_statement=statement_id)  # noqa: E731
        self.report_button = ft.TextButton("Okumada bir sorun mu var? Bildir", icon=ft.Icons.BUG_REPORT_OUTLINED,
                                           visible=False, on_click=report)
        self.view = ft.View(
            route="/statement",
            appbar=ft.AppBar(title=ft.Text("Ekstre önizleme"), actions=[
                ft.IconButton(ft.Icons.BUG_REPORT_OUTLINED, tooltip="Sorun bildir", on_click=report)]),
            controls=[ft.Container(ft.Column([self.header, self.check_text, self.check_list, self.excel_hint,
                                              self.report_button, self.only_flagged, self.tabs], spacing=2, tight=True),
                                   padding=ft.Padding.symmetric(horizontal=16)), self.list,
                      ft.Container(ft.Column([self.delete_after, self.confirm_button], tight=True), padding=16)],
            padding=0,
        )
        self.page.run_task(guarded(self.page, self._load))

    async def _load(self):
        for _ in range(POLL_LIMIT):
            self.statement = await self.state.budget.statements.get(self.statement_id)
            if self.statement["status"] not in ("pending", "parsing"):
                break
            await asyncio.sleep(POLL_SECONDS)
        s = self.statement
        self.report_button.visible = s["status"] not in ("pending", "parsing")
        if s["status"] == "failed":
            self.header.value = f"Ekstre okunamadı: {s['error']}"
            self.header.color = EXPENSE
            self.report_button.content = "Bu ekstreyi bize bildirin, okuyucuyu düzeltelim"
            self.page.update()
            return
        if s["status"] in ("pending", "parsing"):
            self.header.value = "Ekstre hâlâ işleniyor. Daha sonra Ekstreler listesinden açabilirsiniz."
            self.page.update()
            return
        self.lines = await self.state.budget.statements.lines(self.statement_id)
        if not any(line["kind"] == "expense" for line in self.lines):
            self.mode = "lines"  # nothing to chart (e.g. an account statement with income only)
        self._render()

    def _render(self):
        s = self.statement
        editable = s["status"] == "ready"
        selected = [line for line in self.lines if line["action"] != "skip"]
        expense = sum(float(line["amount"]) for line in selected if line["kind"] == "expense")
        income = sum(float(line["amount"]) for line in selected if line["kind"] == "income")
        self.header.value = (
            (f"⚠ {GENERIC_WARNING}\n" if s["is_generic"] else "")
            + f"{s['bank_label']} · {label(TYPES, s['statement_type'])} · "
            f"{fmt_date(s['period_start'])} - {fmt_date(s['period_end'])}\n"
            f"Seçili {len(selected)}/{len(self.lines)} satır · gider {fmt_money(expense)} · gelir {fmt_money(income)}"
            + ("" if editable else f"\nAktarıldı: {s['imported_count']} yeni, {s['matched_count']} eşleşti")
        )
        check, message = s.get("check_status"), s.get("check_message")
        self.check_text.visible = bool(message)
        self.check_text.value = ("✓ " if check == "ok" else "⚠ " if check == "mismatch" else "") + (message or "")
        self.check_text.color = INCOME if check == "ok" else ft.Colors.ORANGE_800 if check == "mismatch" else MUTED
        details = s.get("check_details") or []
        self.check_list.controls = [self._check_row(c) for c in details]
        self.check_list.visible = bool(details) and check != "ok"  # details matter when something is off
        self.excel_hint.visible = check in ("mismatch", "unknown") and s["original_name"].lower().endswith(".pdf")
        if check == "mismatch":
            self.report_button.content = "Toplam tutmuyor: bu ekstreyi bize bildirin"
        flagged = [line for line in self.lines if _warnings(line)]
        self.only_flagged.visible = bool(flagged) and self.mode == "lines"
        self.only_flagged.label = f"Yalnızca kontrol gereken satırlar ({len(flagged)})"
        self.tabs.visible = bool(self.lines)
        self.tabs.content = self._tabs()
        charting = self.mode == "chart"
        self.list.spacing = 12 if charting else 0
        self.list.padding = ft.Padding.symmetric(horizontal=16, vertical=8) if charting else 0
        if charting:
            self.list.controls = self._chart(selected)
        else:
            shown = flagged if self.only_flagged.value and flagged else self.lines
            if self.category_filter:
                shown = [line for line in shown if line["category"] == self.category_filter[0]]
            tiles = [self._tile(line, editable) for line in shown]
            self.list.controls = ([self._filter_chip()] if self.category_filter else []) + (
                tiles or [empty_text("Satır yok.")])
        self.confirm_button.visible = self.delete_after.visible = editable
        self.confirm_button.content = f"{len(selected)} satırı aktar"
        self.page.update()

    # ---------------------------------------------------------------- chart view
    def _tabs(self):
        def tab(key, text):
            on = self.mode == key
            return ft.Container(
                ft.Text(text, size=14, weight=ft.FontWeight.W_600 if on else ft.FontWeight.W_500,
                        color=ACCENT if on else MUTED),
                expand=True, height=40, alignment=ft.Alignment.CENTER, border_radius=9,
                bgcolor=CARD if on else None, on_click=lambda e: self._set_mode(key))
        return ft.Container(ft.Row([tab("chart", "Grafik"), tab("lines", "Satırlar")], spacing=0),
                            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH, border_radius=12, padding=4)

    def _set_mode(self, mode, category=None):
        self.mode, self.category_filter = mode, category
        self._render()

    def _filter_chip(self):
        return ft.Container(ft.Row([ft.Container(
            ft.Row([ft.Text(f"Kategori: {self.category_filter[1]}", size=13),
                    ft.Icon(ft.Icons.CLOSE, size=16, color=MUTED)], spacing=6, tight=True),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH, border_radius=999,
            padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            on_click=lambda e: self._set_mode("lines"))]), padding=ft.Padding.symmetric(horizontal=16, vertical=4))

    def _color(self, category_id, index):
        category = next((c for c in self.state.categories if c["id"] == category_id), None)
        if category is None:
            return CHART[-1]  # uncategorized: neutral grey
        return category.get("color") or CHART[index % (len(CHART) - 1)]

    def _chart(self, selected):
        """Selected expense lines: share per category (ring), spending per week (bars), the largest five."""
        expenses = [line for line in selected if line["kind"] == "expense"]
        if not expenses:
            return [empty_text("Grafik için seçili gider satırı yok.")]
        totals = defaultdict(Decimal)
        for line in expenses:
            totals[line["category"]] += Decimal(line["amount"])
        ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
        colors = {cid: self._color(cid, n) if n < CHART_SLICES else CHART[-1] for n, (cid, _) in enumerate(ranked)}
        return [self._by_category(ranked, colors), self._by_period(expenses), self._largest(expenses, colors)]

    def _by_category(self, ranked, colors):
        total = sum(amount for _, amount in ranked)
        rows = [(cid, self.state.category_name(cid), amount, colors[cid]) for cid, amount in ranked[:CHART_SLICES]]
        rest = ranked[CHART_SLICES:]
        if rest:
            rows.append((None, "Diğer", sum((a for _, a in rest), Decimal(0)), CHART[-1]))

        def legend_row(cid, name, amount, color):
            row = ft.Row([dot(color), ft.Text(name, size=13, expand=True, max_lines=1,
                                              overflow=ft.TextOverflow.ELLIPSIS),
                          ft.Text(f"%{round(amount * 100 / total)}", size=13, weight=ft.FontWeight.W_600)], spacing=8)
            if name == "Diğer" and cid is None:
                return row
            return ft.Container(row, padding=ft.Padding.symmetric(vertical=3), border_radius=6,
                                on_click=lambda e: self._set_mode("lines", (cid, name)))

        legend = ft.Column([legend_row(*r) for r in rows], spacing=4, expand=True)
        ring = donut([(float(a), c) for _, _, a, c in rows], size=136, thickness=18,
                     center_top="toplam gider", center_bottom=fmt_money(total))
        return card(ft.Column([
            section("Kategorilere göre gider"),
            ft.Row([ring, legend], spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            muted("Bir kategoriye dokunun: o kategorinin satırları açılır."),
        ], spacing=10))

    def _by_period(self, expenses):
        days = [date.fromisoformat(line["date"]) for line in expenses]
        s = self.statement
        start = date.fromisoformat(s["period_start"]) if s.get("period_start") else min(days)
        start = min(start, min(days))
        span = (max(days) - start).days
        step, unit = (7, "hf") if span < 42 else (30, "ay")  # long account statements: ~monthly buckets
        buckets = defaultdict(Decimal)
        for line, day in zip(expenses, days):
            buckets[(day - start).days // step] += Decimal(line["amount"])
        count = max(buckets) + 1
        groups = [(f"{i + 1}. {unit}", [float(buckets.get(i, 0))]) for i in range(count)]
        average = sum(buckets.values()) / count
        title = "Haftalara göre gider" if unit == "hf" else "Aylara göre gider"
        return card(ft.Column([
            ft.Row([ft.Text(title, size=16, weight=ft.FontWeight.W_600, expand=True),
                    muted(f"ort. {fmt_money(average)} / {'hafta' if unit == 'hf' else 'ay'}")]),
            grouped_bars(groups, [CHART[0]], height=110, bar_width=28),
        ], spacing=10))

    def _largest(self, expenses, colors):
        top = sorted(expenses, key=lambda line: Decimal(line["amount"]), reverse=True)[:5]
        rows = [ft.Container(ft.Row([
            dot(colors[line["category"]], size=8),
            ft.Column([ft.Text(line["description"], size=14, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                       muted(f"{fmt_date(line['date'])} · {self.state.category_name(line['category'])}")],
                      spacing=0, expand=True),
            ft.Text("-" + fmt_money(line["amount"]), size=14, weight=ft.FontWeight.W_500, color=EXPENSE),
        ], spacing=10), padding=ft.Padding.symmetric(horizontal=16, vertical=8)) for line in top]
        return card(ft.Column([ft.Container(section(f"En büyük {len(top)} harcama"),
                                            padding=ft.Padding.only(left=16, right=16, top=12))] + rows,
                              spacing=0), padding=ft.Padding.only(bottom=8))

    # ---------------------------------------------------------------- lines view
    def _tile(self, line, editable):
        is_expense = line["kind"] == "expense"
        notes = [fmt_date(line["date"]), self.state.category_name(line["category"])]
        if line["installment"]:
            notes.append(f"Taksit: {line['installment']}")
        color = None
        if line["action"] == "refund" and line["refund_info"]:
            r = line["refund_info"]
            where = "bu ekstredeki" if r["in_statement"] else "daha önce aktarılan"
            notes = [fmt_date(line["date"]),
                     f"İade: {where} {fmt_date(r['date'])} tarihli '{r['description']}' harcamasını iptal edecek"]
            color = ft.Colors.ORANGE_800
        elif line["action"] == "match" and line["matched_info"]:
            m = line["matched_info"]
            notes.append(f"Bekleyen kayıtla eşleşecek: {m['description']} ({fmt_date(m['date'])})")
            color = ft.Colors.BLUE_700
        elif line["action"] == "skip":
            notes.append(SKIP_REASONS.get(line["skip_reason"], "Aktarılmayacak"))
            color = MUTED

        checkbox = ft.Checkbox(
            value=line["action"] != "skip",
            disabled=not editable or line["skip_reason"] == "duplicate",
            on_change=lambda e: self.page.run_task(guarded(self.page, lambda: self._toggle(line, e.control.value))),
        )
        subtitle = [ft.Text(" · ".join(filter(None, notes)), color=color)]
        for flag in line.get("flags") or []:  # reader's notes: warnings first need a look, info is context
            warn = flag["level"] == "warn"
            subtitle.append(ft.Text(("⚠ " if warn else "") + flag["text"], size=12,
                                    color=ft.Colors.ORANGE_800 if warn else MUTED))
        return ft.ListTile(
            leading=checkbox,
            title=ft.Text(line["description"]),
            subtitle=ft.Column(subtitle, spacing=2, tight=True),
            trailing=ft.Text(("-" if is_expense else "+") + fmt_money(line["amount"]),
                             color=EXPENSE if is_expense else INCOME),
            on_click=(lambda e: self._edit_dialog(line)) if editable and line["skip_reason"] != "duplicate" else None,
        )

    @staticmethod
    def _check_row(check):
        """One self-check: 'Dönem harcamaları ✓' or 'Dönem ödemeleri ✗ ekstrede 1.250,00 ₺, okunan 1.000,00 ₺'."""
        if check["code"] == "running_balance":
            detail = f"{check['actual']}/{check['expected']} satırda tutuyor"
        else:
            detail = f"ekstrede {fmt_money(check['expected'])}, okunan {fmt_money(check['actual'])}"
        return ft.Text(f"{'✓' if check['ok'] else '✗'} {check['label']}: {detail}", size=12,
                       color=INCOME if check["ok"] else ft.Colors.ORANGE_800)

    async def _update(self, line, data):
        updated = await self.state.budget.statements.update_line(line["id"], data)
        self.lines = [updated if x["id"] == line["id"] else x for x in self.lines]
        self._render()

    @staticmethod
    def _has_refund_target(line):
        return bool(line["refund_target_line"] or (line["refund_info"] and not line["refund_info"]["in_statement"]))

    async def _toggle(self, line, include):
        if not include:
            action = "skip"
        elif self._has_refund_target(line):
            action = "refund"
        else:
            action = "match" if line["matched_transaction"] else "import"
        await self._update(line, {"action": action})

    def _edit_dialog(self, line):
        page = self.page
        actions = [("import", "Gelir/gider olarak aktar"), ("skip", "Aktarma")]
        if self._has_refund_target(line):
            actions.insert(0, ("refund", "İade: ilgili harcamayı iptal et"))
        elif line["matched_transaction"]:
            actions.insert(0, ("match", "Bekleyen kayıtla eşleştir (ödendi yap)"))
        action = dropdown("İşlem", actions, line["action"])
        category = dropdown("Kategori", category_options(self.state, line["kind"], line["category"]),
                            line["category"], with_none=True)

        async def save():
            new_category = dropdown_value(category)
            await self._update(line, {"action": action.value, "category": new_category})
            page.pop_dialog()
            if new_category != line["category"]:
                # backend learned merchant -> category and updated same-merchant lines: reload them
                self.lines = await self.state.budget.statements.lines(self.statement_id)
                self._render()
                toast(page, "Kategori hatırlanacak; aynı işyerinin diğer satırları da güncellendi.")

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(line["description"]),
                content=ft.Column([ft.Text(f"{fmt_date(line['date'])} · {fmt_money(line['amount'])}"), action, category],
                                  tight=True),
                actions=[ft.TextButton("Vazgeç", on_click=lambda e: page.pop_dialog()),
                         ft.FilledButton("Kaydet", on_click=guarded(page, save))],
            )
        )

    async def _confirm(self):
        self.statement = await self.state.budget.statements.confirm(
            self.statement_id, delete_after=bool(self.delete_after.value)
        )
        s = self.statement
        message = f"{s['imported_count']} kayıt aktarıldı, {s['matched_count']} kayıt eşleşti."
        if s["cancelled_count"]:
            message += f" {s['cancelled_count']} harcama iade nedeniyle iptal edildi."
        if s["deleted"]:
            message += " Ekstre bilgileri silindi."
        toast(self.page, message)
        self.state.router.pop()
        await self.on_done()

