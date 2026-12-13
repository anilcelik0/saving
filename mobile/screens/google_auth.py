"""
Google sign-in: the buttons on the login / sign-up screens, the consent step for a new account, linking Google to a password
account and the Google confirmation that replaces the password when freezing / deleting a Google-only account.
The ID token comes from the phone's Credential Manager (own Flet extension); the server verifies it.
"""

import flet as ft

from services.api_client import ApiError

from .legal import AcceptanceList
from .ui import FormError, guarded, toast


def _service(state):
    if getattr(state, "google_auth", None) is None:
        from flet_saving_inputs import GoogleAuth

        state.google_auth = GoogleAuth()
    return state.google_auth


async def client_id(state) -> str:
    """The server's Web client id (cached for the app run); "" hides every Google option."""
    if getattr(state, "google_client_id", None) is None:
        try:
            state.google_client_id = await state.auth.google_config()
        except ApiError:
            return ""  # offline: try again next time
    return state.google_client_id


async def pick_token(state) -> str | None:
    """Shows the account picker; None when cancelled (errors are shown as a toast)."""
    cid = await client_id(state)
    if not cid:
        raise FormError("Google ile giriş şu an kapalı.")
    try:
        result = await _service(state).pick(cid) or {}
    except Exception:
        raise FormError("Google hesabı alınamadı. Tekrar deneyin.")
    if result.get("token"):
        return result["token"]
    if result.get("cancelled"):
        return None
    raise FormError("Google hesabı alınamadı. Tekrar deneyin.")


async def sign_out(state):
    """Forget the chosen Google account on the phone (logout / account closed)."""
    if getattr(state, "google_auth", None) is None:
        return
    try:
        await state.google_auth.sign_out(getattr(state, "google_client_id", None) or None)
    except Exception:
        pass


async def sign_in(state):
    token = await pick_token(state)
    if token:
        await login_with(state, token)


async def login_with(state, token: str, accepted: list | None = None):
    try:
        data = await state.auth.google(token, accepted)
    except ApiError as exc:
        if exc.code == "consent_required":
            await _ask_consent(state, token)
            return
        raise
    state.user = data["user"]
    await state.enter_app()


async def _ask_consent(state, token: str):
    """New account: the legal documents are accepted first, then the same token is sent again."""
    page = state.page
    docs = await state.auth.legal_documents()
    acceptance = AcceptanceList(state, docs)

    async def submit():
        if not acceptance.all_checked:
            raise FormError("Hesap açmak için metinleri okuyup onaylayın.")
        await login_with(state, token, acceptance.ids)

    state.router.push(ft.View(
        route="/google/consent",
        appbar=ft.AppBar(title=ft.Text("Hesap aç")),
        padding=16,
        controls=[ft.Column([
            ft.Text("Bu Google hesabıyla yeni bir Bütçe Defteri hesabı açılacak."),
            acceptance.control,
            ft.FilledButton("Onayla ve devam et", on_click=guarded(page, submit)),
        ], spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)],
    ))


def google_button(state, label: str = "Google ile devam et") -> ft.Control:
    """Full-width Google button (sign in, or open an account after the consent step); hidden until the server
    says Google sign-in is on."""
    page = state.page
    box = ft.Column([], horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    async def load():
        if await client_id(state):
            box.controls = [ft.FilledButton(label, icon=ft.Icons.ACCOUNT_CIRCLE, height=52,
                                            on_click=guarded(page, lambda: sign_in(state)))]
            page.update()

    page.run_task(load)
    return box


async def link(state):
    """Profile: add Google to the signed-in (password) account."""
    token = await pick_token(state)
    if not token:
        return
    data = await state.auth.google(token, link=True)
    state.user = data["user"]
    toast(state.page, "Google hesabın bağlandı.")
