"""
Quick entry by photo or voice. A photo (camera / gallery) or a sentence (the phone's speech recognition, editable)
goes to the server, Claude proposes transactions, the user checks them here and saves the ones they keep.
"""

import asyncio
from datetime import date
from pathlib import Path

import flet as ft

from .form_kit import DateChips, OUTLINE
from .theme import ACCENT, EXPENSE, card, muted
from .ui import FormError, fmt_money, guarded, money_input_value, parse_money, toast

POLL_SECONDS = 1.5
POLL_LIMIT = 80  # ~2 minutes; the server gives up after 3
SPEECH_ERRORS = {
    "error_no_match": "Anlaşılamadı, yeniden deneyin.",
    "error_speech_timeout": "Ses algılanmadı.",
    "error_insufficient_permissions": "Mikrofon izni gerekli (Ayarlar > Uygulamalar).",
    "error_permission": "Mikrofon izni gerekli (Ayarlar > Uygulamalar).",
    "error_network": "Ses tanıma için internet gerekli.",
    "error_network_timeout": "Ses tanıma için internet gerekli.",
    "error_busy": "Ses tanıma meşgul, birkaç saniye sonra deneyin.",
}
EXAMPLES = "ör. “Dün markette kartla 450 lira”, “Maaşım yattı 42 bin”, “Kira 15 bin, elektrik 820 lira”"


def _inputs(state):
    """The two device services (speech, camera) are created once per app run."""
    if getattr(state, "device_inputs", None) is None:
        from flet_saving_inputs import ImageCapture, SpeechInput

        state.device_inputs = {"speech": SpeechInput(), "camera": ImageCapture()}
    return state.device_inputs


async def _check(state) -> bool:
    status = await state.budget.capture.status()
    if not status["enabled"]:
        toast(state.page, "Fotoğraf ve sesle ekleme şu an kapalı.", error=True)
    elif status["remaining"] <= 0 and not status.get("plus"):
        from .plus import offer_plus

        offer_plus(state, f"Bu ayki {status['limit']} ücretsiz hakkını kullandın. Daha fazla fotoğraf ve sesle ekleme",
                   title="Ücretsiz hak doldu")
    elif status["remaining"] <= 0:
        toast(state.page, "Bu ayki hakkınız doldu.", error=True)
    else:
        return True
    return False


async def start_photo(state, source: str, on_saved):
    """source: camera | gallery."""
    if not state.accounts:
        toast(state.page, "Önce Diğer > Hesaplar bölümünden bir hesap ekleyin.", error=True)
        return
    if not await _check(state):
        return
    path = await _inputs(state)["camera"].pick(source=source)
    if not path:
        return
    content = await asyncio.to_thread(Path(path).read_bytes)
    req = await state.budget.capture.photo(content, Path(path).name)
    try:
        Path(path).unlink()  # the resized copy in the app cache
    except OSError:
        pass
    state.router.push(CaptureReview(state, req, on_saved).view)


async def start_voice(state, on_saved):
    if not state.accounts:
        toast(state.page, "Önce Diğer > Hesaplar bölümünden bir hesap ekleyin.", error=True)
        return
    if not await _check(state):
        return
    state.router.push(VoiceCapture(state, on_saved).view)


class VoiceCapture:
    """Big microphone button; the recognized text lands in an editable field, then "Oku" sends it."""

    def __init__(self, state, on_saved):
        self.state, self.page, self.on_saved = state, state.page, on_saved
        self.speech = _inputs(state)["speech"]
        self.speech.on_result = self._result
        self.speech.on_status = self._status
        self.listening = False
        self.base = ""  # text before the current utterance
        self.text = ft.TextField(hint_text="Söyleyin ya da yazın", multiline=True, min_lines=3, max_lines=6,
                                 max_length=1000, border_radius=18, text_size=17)
        self.info = muted(EXAMPLES, size=12, text_align=ft.TextAlign.CENTER)
        self.mic_icon = ft.Icon(ft.Icons.MIC, size=44, color=ft.Colors.ON_PRIMARY)
        self.mic = ft.Container(self.mic_icon, width=96, height=96, border_radius=48, bgcolor=ACCENT,
                                alignment=ft.Alignment.CENTER, ink=True, on_click=guarded(self.page, self._toggle),
                                animate=ft.Animation(200, ft.AnimationCurve.EASE_OUT))
        self.mic_label = muted("Konuşmak için dokunun", size=13)
        self.send = ft.FilledButton("Oku", icon=ft.Icons.AUTO_AWESOME, height=54, expand=True,
                                    on_click=guarded(self.page, self._submit),
                                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=18)))
        self.view = ft.View(
            route="/capture/voice",
            appbar=ft.AppBar(title=ft.Text("Sesle ekle"),
                             leading=ft.IconButton(ft.Icons.CLOSE, tooltip="Kapat", on_click=self._close)),
            controls=[ft.Column([
                ft.Container(ft.Column([
                    ft.Container(height=8),
                    ft.Row([self.mic], alignment=ft.MainAxisAlignment.CENTER),
                    ft.Row([self.mic_label], alignment=ft.MainAxisAlignment.CENTER),
                    self.info,
                    self.text,
                ], spacing=16, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, scroll=ft.ScrollMode.AUTO),
                    expand=True, padding=ft.Padding.symmetric(horizontal=20)),
                ft.Container(ft.Row([self.send]), padding=ft.Padding.only(left=16, right=16, top=12, bottom=20),
                             border=ft.Border.only(top=ft.BorderSide(1, OUTLINE))),
            ], spacing=0, expand=True)],
            padding=0,
        )

    def _paint(self):
        self.mic.bgcolor = EXPENSE if self.listening else ACCENT
        self.mic_icon.icon = ft.Icons.STOP if self.listening else ft.Icons.MIC
        self.mic_label.value = "Dinleniyor... bitirmek için dokunun" if self.listening else "Konuşmak için dokunun"
        self.page.update()

    async def _toggle(self):
        if self.listening:
            await self.speech.stop()
            self.listening = False
            self._paint()
            return
        self.base = (self.text.value or "").strip()
        ok = await self.speech.listen(locale_id="tr_TR")
        if not ok:
            toast(self.page, "Bu telefonda ses tanıma yok. Klavyedeki mikrofonla yazabilirsiniz.", error=True)
            return
        self.listening = True
        self._paint()

    def _result(self, e):
        spoken = (e.text or "").strip()
        self.text.value = f"{self.base} {spoken}".strip() if self.base else spoken
        if e.final:
            self.listening = False
            self._paint()
        else:
            self.page.update()

    def _status(self, e):
        if e.status == "error":
            self.listening = False
            message = SPEECH_ERRORS.get(e.error or "")
            if message:
                toast(self.page, message, error=True)
            self._paint()
        elif e.status in ("done", "notListening") and self.listening:
            self.listening = False
            self._paint()

    def _close(self, e=None):
        if self.listening:
            self.page.run_task(self.speech.cancel)
        self.state.router.pop()

    async def _submit(self):
        text = (self.text.value or "").strip()
        if not text:
            raise FormError("Önce söyleyin ya da yazın.")
        if self.listening:
            await self.speech.stop()
            self.listening = False
        req = await self.state.budget.capture.text(text, "voice")
        self.state.router.pop()
        self.state.router.push(CaptureReview(self.state, req, self.on_saved).view)


class CaptureReview:
    """Waits for the read, then lists the proposals: tick, correct, save."""

    def __init__(self, state, req: dict, on_saved):
        self.state, self.page, self.on_saved = state, state.page, on_saved
        self.req = req
        self.rows: list[dict] = []
        self.body = ft.ListView(expand=True, spacing=12, padding=ft.Padding.only(left=16, right=16, bottom=24))
        self.save = ft.FilledButton("Kaydet", height=54, expand=True, disabled=True,
                                    on_click=guarded(self.page, self._save),
                                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=18)))
        title = "Fotoğraftan" if req.get("source") == "photo" else "Sesten"
        self.view = ft.View(
            route="/capture/review",
            appbar=ft.AppBar(title=ft.Text(f"{title} eklenecekler")),
            controls=[ft.Column([
                self.body,
                ft.Container(ft.Row([self.save]), padding=ft.Padding.only(left=16, right=16, top=12, bottom=20),
                             border=ft.Border.only(top=ft.BorderSide(1, OUTLINE))),
            ], spacing=0, expand=True)],
            padding=0,
        )
        self._waiting()
        self.page.run_task(guarded(self.page, self._poll))

    # ---------------------------------------------------------------- loading
    def _waiting(self):
        self.body.controls = [ft.Container(ft.Column([
            ft.ProgressRing(),
            ft.Text("Okunuyor...", size=16, weight=ft.FontWeight.W_600),
            muted("Birkaç saniye sürebilir."),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12), padding=48, alignment=ft.Alignment.CENTER)]

    async def _poll(self):
        for _ in range(POLL_LIMIT):
            if self.req["status"] != "pending":
                break
            await asyncio.sleep(POLL_SECONDS)
            self.req = await self.state.budget.capture.get(self.req["id"])
        self._render()

    # ---------------------------------------------------------------- proposals
    def _account_options(self):
        options = []
        for a in self.state.accounts:
            if a["is_archived"]:
                continue
            options.append((a["id"], a["name"]))
            if a.get("statement_day"):
                options.append((f"{a['id']}|card", self.state.card_name(a["id"])))
        return options

    def _initial_account(self, options, payment: str):
        keys = [k for k, _ in options]
        if payment == "card":
            card_key = next((k for k in keys if k.endswith("|card")), None)
            if card_key:
                return card_key
        preferred = self.state.settings.default_account if self.state.settings else None
        return preferred if preferred in keys else keys[0]

    def _categories(self, kind):
        return [(c["id"], c["name"]) for c in self.state.categories if c["kind"] == kind and not c["is_archived"]]

    def _row(self, proposal: dict, options) -> dict:
        row = {"proposal": proposal}
        row["check"] = ft.Checkbox(value=True, on_change=lambda e: self._count())
        row["kind"] = ft.SegmentedButton(
            segments=[ft.Segment(value="expense", label=ft.Text("Gider")),
                      ft.Segment(value="income", label=ft.Text("Gelir"))],
            selected=[proposal["kind"]], show_selected_icon=False,
            on_change=lambda e: self._kind_changed(row))
        row["amount"] = ft.TextField(value=money_input_value(proposal["amount"]), suffix=ft.Text(" ₺"), dense=True,
                                     keyboard_type=ft.KeyboardType.NUMBER, text_size=18, expand=True,
                                     text_style=ft.TextStyle(weight=ft.FontWeight.W_700))
        row["description"] = ft.TextField(value=proposal["description"], dense=True, label="Açıklama")
        row["category"] = ft.Dropdown(label="Kategori", dense=True, expand=True,
                                      options=[ft.DropdownOption(key="", text="Seçilmedi")]
                                      + [ft.DropdownOption(key=k, text=t) for k, t in
                                         self._categories(proposal["kind"])],
                                      value=proposal.get("category") or "")
        row["account"] = ft.Dropdown(label="Hesap", dense=True, expand=True,
                                     options=[ft.DropdownOption(key=k, text=t) for k, t in options],
                                     value=self._initial_account(options, proposal.get("payment", "")))
        row["date"] = DateChips(self.page, proposal["date"])
        extra = []
        if proposal.get("installments"):
            extra.append(muted(f"{proposal['installments']} taksit olarak eklenecek (tutar = toplam)."))
        row["control"] = card(ft.Column([
            ft.Row([row["check"], row["amount"], row["kind"]], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            row["description"],
            ft.Row([row["category"], row["account"]], spacing=8),
            row["date"].control,
            *extra,
        ], spacing=10), padding=12)
        return row

    def _kind_changed(self, row):
        kind = next(iter(row["kind"].selected or ["expense"]))
        row["category"].options = ([ft.DropdownOption(key="", text="Seçilmedi")]
                                    + [ft.DropdownOption(key=k, text=t) for k, t in self._categories(kind)])
        row["category"].value = ""
        self.page.update()

    def _count(self):
        n = sum(1 for r in self.rows if r["check"].value)
        self.save.disabled = n == 0
        self.save.content = f"{n} kaydı ekle" if n else "Kaydet"
        self.page.update()

    def _render(self):
        req = self.req
        controls = []
        if req["status"] == "pending":
            controls.append(muted("Okuma uzun sürdü. Biraz sonra yeniden deneyin."))
        elif req["status"] == "failed":
            controls.append(card(ft.Row([ft.Icon(ft.Icons.ERROR_OUTLINE, color=EXPENSE),
                                         ft.Text(req.get("error") or "Okunamadı.", expand=True)], spacing=12)))
        else:
            if req.get("text"):
                controls.append(muted(f"“{req['text']}”", size=13, italic=True))
            if req.get("note"):
                controls.append(card(ft.Row([ft.Icon(ft.Icons.INFO_OUTLINE, color=ACCENT),
                                             ft.Text(req["note"], expand=True, size=13)], spacing=12), padding=12))
            options = self._account_options()
            self.rows = [self._row(p, options) for p in req.get("rows", [])]
            if not self.rows:
                controls.append(muted("Eklenecek bir kayıt bulunamadı."))
            controls += [r["control"] for r in self.rows]
            if self.rows:
                controls.append(muted("Kontrol edin; yapay zekâ hata yapabilir.", size=11))
        self.body.controls = controls
        self._count()

    # ---------------------------------------------------------------- save
    async def _save(self):
        chosen = [r for r in self.rows if r["check"].value]
        payloads = []
        for i, r in enumerate(chosen, 1):
            if not r["account"].value:
                raise FormError("Bir hesap seçin.")
            account_id, _, card_flag = r["account"].value.partition("|")
            kind = next(iter(r["kind"].selected or ["expense"]))
            try:
                amount = parse_money(r["amount"].value)
            except FormError as exc:
                raise FormError(f"{i}. kayıt: {exc}") from exc
            payload = {"kind": kind, "amount": amount, "date": r["date"].iso or date.today().isoformat(),
                       "description": (r["description"].value or "").strip(),
                       "category": r["category"].value or None, "account": account_id,
                       "is_card": bool(card_flag), "repeat": "none"}
            installments = r["proposal"].get("installments") or 0
            if kind == "expense" and installments >= 2:
                payload.update(repeat="installment", installment_count=installments,
                               description=payload["description"] or "Taksitli alım")
            payloads.append(payload)
        self.save.disabled = True
        self.page.update()
        saved = 0
        try:
            for r, payload in zip(chosen, payloads):
                await self.state.budget.transactions.create(payload)
                saved += 1
                r["check"].value = False  # a retry after an error must not save it twice
                r["control"].visible = False
        finally:
            if saved < len(payloads):
                self._count()
        total = sum(float(p["amount"]) for p in payloads)
        toast(self.page, f"{saved} kayıt eklendi ({fmt_money(total)}).")
        self.state.router.pop()
        await self.on_saved()
