"""
Plus (decided 2026-12-13): the budget is free; Plus adds photo / voice entry, the monthly summary assistant, the
summary PDF and more Claude statement reads. The server decides (budget/plan/); this screen only shows it.
Buying comes with the store integration (RevenueCat); until then the page explains the plan.
"""

import flet as ft

from .theme import card, icon_badge, muted, section
from .ui import fmt_date, guarded

PERKS = [
    (ft.Icons.PHOTO_CAMERA, "#0EA5E9", "Fotoğrafla ve sesle ekleme",
     "Fiş, fatura ya da bir cümleyle hareket ekle: ayda 60 (ücretsiz: 2)"),
    (ft.Icons.AUTO_AWESOME, "#7C3AED", "Aylık özet asistanı", "Ayını yorumlatır, öneriler sunar"),
    (ft.Icons.PICTURE_AS_PDF_OUTLINED, "#DC2626", "PDF rapor", "Ayın özeti grafiklerle, paylaşmaya hazır"),
    (ft.Icons.FACT_CHECK, "#0F766E", "Daha fazla ekstre kontrolü",
     "Okuyucumuzun doğrulayamadığı ekstreleri Claude yeniden okur"),
]


def _perk(icon, color, title, subtitle):
    return ft.Row([icon_badge(icon, color, size=40),
                   ft.Column([ft.Text(title, weight=ft.FontWeight.W_600), muted(subtitle, size=13)],
                             spacing=2, expand=True)], spacing=12)


def plus_view(state) -> ft.View:
    page = state.page
    status = ft.Column([ft.ProgressRing(width=20, height=20)])

    async def load():
        p = await state.budget.plan()
        ai = p["statement_ai"]
        lines = [ft.Text("Plus üyesisin" if p["plus"] else "Ücretsiz plan", size=18, weight=ft.FontWeight.W_700)]
        if p["plus"] and p.get("expires_at"):
            lines.append(muted(f"Yenileme / bitiş: {fmt_date(p['expires_at'][:10])}", size=13))
        lines.append(muted(f"Bu ay Claude ekstre kontrolü: {ai['remaining']}/{ai['limit']} hak kaldı", size=13))
        cap = p["capture"]
        lines.append(muted(f"Fotoğraf / sesle ekleme: bu ay {cap['remaining']}/{cap['limit']} hak kaldı", size=13))
        if not p["plus"]:
            lines.append(muted("Abonelik yakında uygulama içinden alınabilecek.", size=13))
        status.controls = lines
        page.update()

    page.run_task(guarded(page, load))
    return ft.View(route="/plus", appbar=ft.AppBar(title=ft.Text("Plus")), padding=16, controls=[ft.ListView([
        card(status),
        section("Plus ile gelenler"),
        card(ft.Column([_perk(*p) for p in PERKS], spacing=16)),
        muted("Ücretsiz planda bütçe, hesaplar, ekstre yükleme, raporlar ve yatırımlar sınırsızdır; Claude ayda "
              "1 ekstreyi kontrol eder, fotoğraf / sesle ayda 2 ekleme yapılır.", size=12),
    ], spacing=12, expand=True)])


async def require_plus(state, feature: str) -> bool:
    """True for Plus members; otherwise explains the feature is Plus-only and offers the Plus page."""
    if (await state.budget.plan())["plus"]:
        return True
    offer_plus(state, feature)
    return False


def offer_plus(state, feature: str, title: str = "Plus'a özel"):
    page = state.page

    def close(e=None):
        page.pop_dialog()

    def show(e):
        close()
        state.router.push(plus_view(state))

    page.show_dialog(ft.AlertDialog(
        title=ft.Text(title),
        content=ft.Text(f"{feature} Plus üyelere açık."),
        actions=[ft.TextButton("Kapat", on_click=close), ft.FilledButton("Plus'ı incele", on_click=show)],
    ))
