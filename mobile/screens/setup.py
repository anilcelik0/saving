"""
First-run setup (2026-12-13): instead of a picture tour, a short wizard that creates the user's real data:
the first account(s), an optional monthly salary (a recurring income) and a first entry, then a hint on the
+ button. Every step can be skipped. The picture tour stays in Diğer > Uygulama turu.
"""

import calendar
from datetime import date

import flet as ft

from .choices import ACCOUNT_TYPES
from .form_kit import Chips, big_amount, field, inline_text, plain_input
from .theme import CARD, INCOME, MUTED, ai_card, icon_badge, muted
from .ui import FormError, fmt_money, guarded, parse_int, parse_money

STEPS = 4


def _next_payday(day: int, today: date | None = None) -> date:
    """This month's payday if it is still ahead (or today), else next month's; short months use their last day."""
    today = today or date.today()
    year, month = today.year, today.month
    for _ in range(2):
        candidate = date(year, month, min(day, calendar.monthrange(year, month)[1]))
        if candidate >= today:
            return candidate
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return candidate


def _title(text, sub):
    return ft.Column([ft.Text(text, size=24, weight=ft.FontWeight.W_800),
                      ft.Text(sub, size=15, color=MUTED)], spacing=6)


def _check_row(icon, color, text):
    return ft.Row([icon_badge(icon, color, size=36), ft.Text(text, size=15, weight=ft.FontWeight.W_600, expand=True)],
                  spacing=12)


def setup_view(state, on_finish) -> ft.View:
    """on_finish(action) is awaited at the end: None, "photo", "voice", "statement" or "entry"."""
    page = state.page
    step = {"i": 0}
    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=18,
                     horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    bar = ft.ProgressBar(value=0, border_radius=4, height=6)
    primary = ft.FilledButton("", height=54, expand=True,
                              style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=18)))
    secondary = ft.TextButton("")
    skip = ft.TextButton("Atla", on_click=lambda e: page.run_task(guarded(page, lambda: on_finish(None))))

    # ---- step 1: accounts
    name = inline_text(hint="Hesap adı (ör. Ziraat Maaş)", width=280)
    opening = big_amount(hint="0")
    account_type = Chips(ACCOUNT_TYPES, "bank", on_change=lambda v: _toggle_card())
    statement_day = plain_input(hint="Boş bırakılabilir (1-31)", number=True)
    card_day = field("Kredi kartı kesim günü (isteğe bağlı)", statement_day)
    added = ft.Column(spacing=8)

    def _toggle_card():
        card_day.visible = account_type.value == "bank"
        page.update()

    def _render_added():
        added.controls = [
            ft.Container(ft.Row([ft.Icon(ft.Icons.CHECK_CIRCLE, color=INCOME, size=20),
                                 ft.Text(a["name"], weight=ft.FontWeight.W_600, expand=True),
                                 muted(fmt_money(a.get("opening_balance") or 0), size=13)], spacing=10),
                         bgcolor=CARD, border_radius=14, padding=12)
            for a in state.accounts if not a.get("is_archived")
        ]

    async def _create_account() -> bool:
        """False when the form is empty (nothing to save)."""
        if not (name.value or "").strip():
            if (opening.value or "").strip():
                raise FormError("Hesaba bir ad ver.")
            return False
        day = parse_int(statement_day, "Kesim günü") if account_type.value == "bank" else None
        if day is not None and day > 31:
            raise FormError("Kesim günü 1 ile 31 arasında olmalı.")
        await state.budget.accounts.create({
            "name": name.value.strip(), "account_type": account_type.value,
            "opening_balance": parse_money(opening.value or "0", allow_negative=True, allow_zero=True),
            "statement_day": day,
        })
        await state.load_refs()
        name.value = opening.value = statement_day.value = ""
        _render_added()
        return True

    # ---- step 2: salary
    salary = big_amount(hint="0")
    payday = plain_input(hint="1-31", number=True)
    salary_account = Chips([])

    async def _create_salary() -> bool:
        if not (salary.value or "").strip():
            return False
        amount = parse_money(salary.value)
        day = parse_int(payday, "Maaş günü", required=True)
        if day > 31:
            raise FormError("Maaş günü 1 ile 31 arasında olmalı.")
        if not salary_account.value:
            raise FormError("Maaşın yattığı hesabı seç.")
        category = next((c["id"] for c in state.categories if c["kind"] == "income" and not c.get("is_archived")
                         and c["name"].casefold() == "maaş"), None)
        await state.budget.transactions.create({
            "kind": "income", "amount": amount, "date": _next_payday(day).isoformat(), "description": "Maaş",
            "category": category, "account": salary_account.value, "auto_pay": True, "is_card": False, "note": "",
            "repeat": "recurring", "frequency": "monthly", "end_date": None,
        })
        return True

    # ---- steps
    def render():
        i = step["i"]
        bar.value = (i + 1) / STEPS
        secondary.visible = True
        skip.visible = i < STEPS - 1
        if i == 0:
            body.controls = [
                ft.Container(icon_badge(ft.Icons.ACCOUNT_BALANCE_WALLET, ft.Colors.PRIMARY, size=72),
                             margin=ft.Margin.only(top=12), alignment=ft.Alignment.CENTER_LEFT),
                _title("Merhaba! 👋", "Bütçe Defteri'ni birlikte 1 dakikada kuralım. Girdiğin her şey "
                                     "sonradan değiştirilebilir."),
                _check_row(ft.Icons.ACCOUNT_BALANCE, "#0F766E", "Hesaplarını ve bugünkü bakiyelerini ekle"),
                _check_row(ft.Icons.PAYMENTS, "#16A34A", "Maaşını bir kez gir, her ay kendiliğinden eklensin"),
                _check_row(ft.Icons.AUTO_AWESOME, "#DB2777", "İlk kaydını fotoğrafla, sesle ya da ekstreyle ekle"),
            ]
            primary.content, secondary.visible = "Başlayalım", False
        elif i == 1:
            _render_added()
            card_day.visible = account_type.value == "bank"
            has = bool(added.controls)
            body.controls = [
                _title("Hesapların", "Banka ve nakit hesaplarını bugünkü bakiyeleriyle ekle. Kredi kartın varsa "
                                     "bağlı olduğu banka hesabına kesim gününü yazman yeter."),
                added,
                ft.Container(ft.Column([opening, name], horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                       spacing=4), bgcolor=CARD, border_radius=18, padding=12),
                field("Tür", account_type.control),
                card_day,
            ]
            primary.content = "Kaydet ve devam et" if not has else "Devam et"
            secondary.content = "Kaydet, bir hesap daha ekle"
        elif i == 2:
            accounts = [a for a in state.accounts if not a.get("is_archived")]
            salary_account.set_options([(a["id"], a["name"]) for a in accounts], salary_account.value)
            body.controls = [
                _title("Maaşın var mı?", "Tutarı ve yattığı günü bir kez gir; her ay otomatik gelir olarak "
                                         "eklenir, ay sonu tahminin ilk günden doğru olur."),
                ft.Container(ft.Column([salary, muted("Aylık net maaş", size=13)],
                                       horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4),
                             bgcolor=CARD, border_radius=18, padding=12),
                field("Ayın kaçında yatıyor?", payday),
                field("Yattığı hesap", salary_account.control) if accounts
                else muted("Maaşı eklemek için önce bir hesap gerekli; bu adımı geçebilirsin.", size=13),
            ]
            primary.content, secondary.content = "Kaydet ve devam et", "Maaşım yok, geç"
        else:
            body.controls = [
                _title("Hazırsın! 🎉", "İlk kaydını nasıl eklemek istersin?"),
                ai_card("Tanış: yapay zekâ yardımcın",
                        "Fişin fotoğrafını çek ya da “dün markette 450 lira harcadım” de; tutarı, tarihi ve "
                        "kategoriyi o bulsun, sen sadece onayla. Ücretsiz planda ayda 2 kez.",
                        ft.Row([_pill_button("Fotoğrafla", ft.Icons.PHOTO_CAMERA, "photo"),
                                _pill_button("Sesle", ft.Icons.MIC, "voice")], spacing=10)),
                _choice(ft.Icons.UPLOAD_FILE, "#1D4ED8", "Ekstreni yükle", "PDF / Excel; hareketler kendiliğinden "
                                                                          "gelir", "statement"),
                _choice(ft.Icons.EDIT_NOTE, "#0F766E", "Elle ekle", "Tutar, isim, kategori", "entry"),
            ]
            primary.content, secondary.visible = "Ana ekrana geç", False

    def _pill_button(text, icon, action):
        return ft.Container(
            ft.Row([ft.Icon(icon, size=18, color="#7C3AED"),
                    ft.Text(text, size=14, weight=ft.FontWeight.W_700, color="#7C3AED")],
                   spacing=6, alignment=ft.MainAxisAlignment.CENTER),
            bgcolor=ft.Colors.WHITE, border_radius=999, padding=ft.Padding.symmetric(horizontal=16, vertical=10),
            expand=True, ink=True, on_click=lambda e: page.run_task(guarded(page, lambda: on_finish(action))),
        )

    def _choice(icon, color, title, sub, action):
        return ft.Container(
            ft.Row([icon_badge(icon, color, size=40),
                    ft.Column([ft.Text(title, weight=ft.FontWeight.W_600), muted(sub, size=12)], spacing=2,
                              expand=True),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, color=MUTED)], spacing=12),
            bgcolor=CARD, border_radius=18, padding=14, ink=True,
            on_click=lambda e: page.run_task(guarded(page, lambda: on_finish(action))),
        )

    def go(i):
        step["i"] = i
        render()
        page.update()

    async def primary_clicked():
        i = step["i"]
        if i == 1:
            if not await _create_account() and not state.accounts:
                raise FormError("Devam etmek için bir hesap ekle ya da bu adımı atla.")
        elif i == 2:
            await _create_salary()
        if i < STEPS - 1:
            go(i + 1)
        else:
            await on_finish(None)

    async def secondary_clicked():
        i = step["i"]
        if i == 1:
            if not await _create_account():
                raise FormError("Önce hesap adını yaz.")
            go(1)
        elif i == 2:
            go(3)

    primary.on_click = guarded(page, primary_clicked)
    secondary.on_click = guarded(page, secondary_clicked)
    render()
    return ft.View(
        route="/setup",
        padding=0,
        bgcolor=ft.Colors.SURFACE,
        controls=[ft.SafeArea(ft.Column([
            ft.Container(ft.Row([ft.Container(bar, expand=True), skip], spacing=12),
                         padding=ft.Padding.only(left=24, right=8, top=8)),
            ft.Container(body, padding=ft.Padding.symmetric(horizontal=24), expand=True),
            ft.Container(ft.Column([ft.Row([primary]), secondary], spacing=6,
                                   horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                         padding=ft.Padding.only(left=24, right=24, top=12, bottom=16)),
        ], spacing=8, expand=True), expand=True)],
    )
