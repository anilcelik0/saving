"""Monthly summary assistant: a chat about one month's figures (Claude on the server). The user types or taps a
suggested question; the thread of each month is kept and can be reopened; questions per month are limited."""

import asyncio

import flet as ft

from .choices import MONTHS
from .theme import ACCENT, CARD, MUTED, card, muted
from .ui import guarded, toast

POLL_SECONDS, POLL_LIMIT = 2, 60
DISCLAIMER = "Yorumlar yapay zekâ ile üretilir; yatırım tavsiyesi değildir."


def month_title(key: str) -> str:
    return f"{MONTHS[int(key[5:7]) - 1]} {key[:4]}"


class AssistantScreen:
    def __init__(self, state, month_key: str):
        self.state = state
        self.page = state.page
        self.month = month_key
        self.data = None
        self.subtitle = ft.Text(month_title(month_key), size=12, color=MUTED)
        self.list = ft.ListView(expand=True, spacing=10, padding=16, auto_scroll=True)
        self.input = ft.TextField(hint_text="Bu ay hakkında bir şey sorun...", expand=True, multiline=True,
                                  min_lines=1, max_lines=3, max_length=500, border_radius=24,
                                  on_submit=lambda e: self._send_typed())
        self.send = ft.IconButton(ft.Icons.SEND, tooltip="Gönder", icon_color=ACCENT,
                                  on_click=lambda e: self._send_typed())
        self.footer = muted("", size=11)
        self.composer = ft.Container(ft.Column([ft.Row([self.input, self.send],
                                                       vertical_alignment=ft.CrossAxisAlignment.END),
                                                self.footer], spacing=2, tight=True),
                                     padding=ft.Padding.only(left=12, right=8, top=8, bottom=12),
                                     bgcolor=ft.Colors.SURFACE)
        self.view = ft.View(
            route="/assistant",
            appbar=ft.AppBar(title=ft.Column([ft.Text("Özet asistanı"), self.subtitle], spacing=0, tight=True),
                             actions=[ft.IconButton(ft.Icons.HISTORY, tooltip="Eski sohbetler",
                                                    on_click=lambda e: self._threads())]),
            controls=[ft.Column([self.list, self.composer], spacing=0, expand=True)],
            padding=0,
        )
        self.page.run_task(guarded(self.page, self._load))

    # ---------------------------------------------------------------- data
    async def _load(self):
        self.data = await self.state.reports.assistant(self.month)
        self._render()
        if self._pending():
            await self._poll()

    def _pending(self) -> bool:
        return any(m["status"] == "pending" for m in (self.data or {}).get("messages", []))

    async def _poll(self):
        for _ in range(POLL_LIMIT):
            await asyncio.sleep(POLL_SECONDS)
            self.data = await self.state.reports.assistant(self.month)
            self._render()
            if not self._pending():
                return

    async def _ask(self, text: str):
        text = text.strip()
        if not text or self._pending():
            return
        self.input.value = ""
        self.data = await self.state.reports.ask_assistant(self.month, text)
        self._render()
        await self._poll()

    def _send_typed(self):
        self.page.run_task(guarded(self.page, lambda: self._ask(self.input.value or "")))

    # ---------------------------------------------------------------- view
    def _render(self):
        d = self.data
        self.subtitle.value = month_title(self.month)
        if not d["enabled"]:
            self.list.controls = [card(ft.Column([
                ft.Text("Asistan şu an kullanılamıyor", weight=ft.FontWeight.W_600),
                muted("Daha sonra tekrar deneyin.")], spacing=6))]
            self.composer.visible = False
            self.page.update()
            return
        controls = [self._bubble_assistant(
            f"{month_title(self.month)} özetin hazır. Ne öğrenmek istersin? Aşağıdaki önerilerden birine dokunabilir "
            "ya da kendi sorunu yazabilirsin.")] if not d["messages"] else []
        for m in d["messages"]:
            controls.append(self._bubble_user(m["text"]) if m["role"] == "user" else self._bubble_answer(m))
        busy = self._pending()
        if d["suggestions"] and not busy and d["remaining"]:
            controls.append(ft.Row([self._chip(s) for s in d["suggestions"]], wrap=True, spacing=6, run_spacing=6))
        self.list.controls = controls
        self.input.disabled = self.send.disabled = busy or not d["remaining"]
        self.footer.value = (f"Bu ay {d['remaining']}/{d['limit']} soru hakkınız kaldı · {DISCLAIMER}"
                             if d["remaining"] else f"Bu ayki soru hakkınız doldu, gelecek ay yenilenir. · {DISCLAIMER}")
        self.composer.visible = True
        self.page.update()

    @staticmethod
    def _bubble_user(text):
        return ft.Row([ft.Container(ft.Text(text, color=ft.Colors.ON_PRIMARY_CONTAINER), bgcolor=ft.Colors.PRIMARY_CONTAINER,
                                    padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                                    border_radius=ft.BorderRadius.only(top_left=16, top_right=16, bottom_left=16,
                                                                       bottom_right=4))],
                      alignment=ft.MainAxisAlignment.END)

    @staticmethod
    def _bubble_assistant(content):
        body = ft.Markdown(content, selectable=True, extension_set=ft.MarkdownExtensionSet.GITHUB_WEB) \
            if isinstance(content, str) else content
        return ft.Row([ft.Container(body, bgcolor=CARD, padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                                    border_radius=ft.BorderRadius.only(top_left=16, top_right=16, bottom_left=4,
                                                                       bottom_right=16), expand=True)],
                      alignment=ft.MainAxisAlignment.START)

    def _bubble_answer(self, m):
        if m["status"] == "pending":
            return self._bubble_assistant(ft.Row([ft.ProgressRing(width=16, height=16, stroke_width=2),
                                                  muted("Yazıyor...", size=13)], spacing=10, tight=True))
        if m["status"] == "failed":
            return self._bubble_assistant(ft.Text(m["text"] or "Cevap alınamadı.", color=ft.Colors.ERROR))
        return self._bubble_assistant(m["text"])

    def _chip(self, text):
        return ft.Container(ft.Text(text, size=13, color=ACCENT), border=ft.Border.all(1, ACCENT), border_radius=999,
                            padding=ft.Padding.symmetric(horizontal=12, vertical=8), ink=True,
                            on_click=lambda e: self.page.run_task(guarded(self.page, lambda: self._ask(text))))

    def _threads(self):
        months = (self.data or {}).get("threads") or []
        if not months:
            toast(self.page, "Henüz kayıtlı sohbet yok.")
            return

        def open_month(key):
            self.page.pop_dialog()
            self.month = key
            self.page.run_task(guarded(self.page, self._load))

        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text("Eski sohbetler"),
            content=ft.Column([ft.ListTile(title=ft.Text(month_title(k)), on_click=lambda e, k=k: open_month(k))
                               for k in months], tight=True, scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton("Kapat", on_click=lambda e: self.page.pop_dialog())]))
