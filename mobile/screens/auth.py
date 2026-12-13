import flet as ft

from .google_auth import google_button
from .legal import AcceptanceList, document_view
from .ui import FormError, guarded, text_field


def _legal_links(state) -> ft.Row:
    def link(kind, title):
        return ft.TextButton(title, on_click=lambda e: state.router.push(document_view(state, kind, title)))

    return ft.Row([link("privacy", "Gizlilik Politikası"), link("kvkk", "KVKK Aydınlatma Metni")],
                  alignment=ft.MainAxisAlignment.CENTER, wrap=True)


def _start_view(state, route: str, title: str, google_label: str, email_label: str, open_email,
                footer: ft.Control | None) -> ft.View:
    """Entry screens: Google or e-mail, one big button each."""
    controls = [
        ft.Text("Bütçe Defteri", size=30, weight=ft.FontWeight.BOLD),
        ft.Text(title, size=15, color=ft.Colors.ON_SURFACE_VARIANT),
        ft.Container(height=20),
        google_button(state, google_label),
        ft.OutlinedButton(email_label, icon=ft.Icons.MAIL_OUTLINE, height=52, on_click=lambda e: open_email()),
    ]
    if footer:
        controls.append(ft.Container(footer, alignment=ft.Alignment.CENTER, padding=ft.Padding.only(top=8)))
    controls.append(_legal_links(state))
    return ft.View(
        route=route,
        padding=24,
        vertical_alignment=ft.MainAxisAlignment.CENTER,
        controls=[ft.Column(controls, spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)],
    )


def login_view(state) -> ft.View:
    return _start_view(
        state, "/login", "Bütçeni kolayca takip et.", "Google ile devam et", "E-posta ile devam et",
        lambda: state.router.push(email_login_view(state)),
        ft.TextButton("Hesabın yok mu? Kayıt ol", on_click=lambda e: state.router.push(signup_view(state))),
    )


def signup_view(state) -> ft.View:
    view = _start_view(
        state, "/signup", "Yeni hesap aç.", "Google ile kayıt ol", "E-posta ile kayıt ol",
        lambda: state.router.push(register_view(state)), None,
    )
    view.appbar = ft.AppBar(title=ft.Text("Kayıt ol"))
    return view


def email_login_view(state) -> ft.View:
    page = state.page
    identifier = text_field("Kullanıcı adı veya e-posta", autofocus=True)
    password = ft.TextField(label="Şifre", password=True, can_reveal_password=True)

    async def submit():
        if not identifier.value or not password.value:
            raise FormError("Kullanıcı adı/e-posta ve şifre gerekli.")
        await state.login(identifier.value, password.value)

    handler = guarded(page, submit)
    password.on_submit = handler
    return ft.View(
        route="/login/email",
        appbar=ft.AppBar(title=ft.Text("E-posta ile giriş")),
        padding=24,
        controls=[ft.Column([identifier, password, ft.FilledButton("Giriş yap", height=52, on_click=handler)],
                            spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)],
    )


def register_view(state) -> ft.View:
    page = state.page
    username = text_field("Kullanıcı adı")
    email = text_field("E-posta", keyboard_type=ft.KeyboardType.EMAIL)
    password = ft.TextField(label="Şifre", password=True, can_reveal_password=True)
    password2 = ft.TextField(label="Şifre (tekrar)", password=True, can_reveal_password=True)
    first_name = text_field("Ad (opsiyonel)")
    last_name = text_field("Soyad (opsiyonel)")
    legal_box = ft.Column([ft.ProgressRing(width=20, height=20)])
    current = {"acceptance": None}

    async def load_documents():
        docs = await state.auth.legal_documents()
        current["acceptance"] = AcceptanceList(state, docs) if docs else None
        legal_box.controls = [current["acceptance"].control] if docs else []
        page.update()

    async def submit():
        if password.value != password2.value:
            raise FormError("Şifreler eşleşmiyor.")
        acceptance = current["acceptance"]
        if acceptance and not acceptance.all_checked:
            raise FormError("Kayıt olmak için metinleri okuyup onaylayın.")
        await state.register(
            username=username.value,
            email=email.value,
            password=password.value,
            first_name=first_name.value,
            last_name=last_name.value,
            accepted_documents=acceptance.ids if acceptance else [],
        )

    page.run_task(guarded(page, load_documents))
    return ft.View(
        route="/register",
        appbar=ft.AppBar(title=ft.Text("E-posta ile kayıt ol")),
        padding=16,
        controls=[
            ft.Column(
                [username, email, password, password2, first_name, last_name, legal_box,
                 ft.FilledButton("Kayıt ol", on_click=guarded(page, submit))],
                spacing=12,
                scroll=ft.ScrollMode.AUTO,
                expand=True,
            )
        ],
    )
