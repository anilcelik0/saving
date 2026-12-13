"""
Plus (decided 2026-12-13): the budget is free; Plus adds photo / voice entry, the monthly summary assistant, the
summary PDF and more Claude statement reads. The server decides (budget/plan/); this screen only shows it.
Buying (2026-12-13): Google Play subscription through RevenueCat (monthly / annual packages of the current
offering); the webhook gives Plus on the server, the app then reloads the plan. The RevenueCat key comes from the
plan payload ("store_key"); empty = buying is off.
"""

import asyncio

import flet as ft

from .theme import ACCENT, card, icon_badge, muted, section
from .ui import FormError, fmt_date, guarded, toast

SUBSCRIPTIONS_URL = "https://play.google.com/store/account/subscriptions"
STORE_ERRORS = {
    "networkError": "Mağazaya ulaşılamadı. Bağlantını kontrol et.",
    "paymentPendingError": "Ödeme onay bekliyor; onaylanınca Plus açılır.",
    "productAlreadyPurchasedError": "Bu abonelik zaten var. \"Satın alımları geri yükle\"yi dene.",
    "storeProblemError": "Google Play şu an yanıt vermiyor. Biraz sonra tekrar dene.",
    "product_missing": "Plus mağazada bulunamadı.",
}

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


def _store(state):
    if getattr(state, "store", None) is None:
        from flet_saving_inputs import Store

        state.store = Store()
    return state.store


async def _wait_for_plus(state, seconds=40) -> bool:
    """The webhook reaches the server a moment after the purchase."""
    for _ in range(seconds // 2):
        if (await state.budget.plan())["plus"]:
            return True
        await asyncio.sleep(2)
    return False


def plus_view(state) -> ft.View:
    page = state.page
    status = ft.Column([ft.ProgressRing(width=20, height=20)])
    buy_box = ft.Column([], spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    chosen = {"plan": "annual"}
    ctx = {}

    def plan_tile(key, title, price, note):
        selected = chosen["plan"] == key

        def pick(e):
            chosen["plan"] = key
            render_buy()

        return ft.Container(
            ft.Row([
                ft.Icon(ft.Icons.RADIO_BUTTON_CHECKED if selected else ft.Icons.RADIO_BUTTON_UNCHECKED,
                        color=ACCENT if selected else ft.Colors.OUTLINE),
                ft.Column([ft.Text(title, weight=ft.FontWeight.W_600), muted(note, size=12)], spacing=2, expand=True),
                ft.Text(price, weight=ft.FontWeight.W_700, size=16),
            ], spacing=12),
            padding=14, border_radius=14, on_click=pick, ink=True,
            border=ft.Border.all(2 if selected else 1, ACCENT if selected else ft.Colors.OUTLINE_VARIANT),
        )

    async def buy():
        result = await _store(state).buy(ctx["key"], state.user["id"], chosen["plan"])
        if result.get("cancelled"):
            return
        if result.get("error"):
            raise FormError(STORE_ERRORS.get(result["error"], "Satın alma tamamlanamadı. Tekrar dene."))
        toast(page, "Ödeme alındı, Plus açılıyor...")
        if await _wait_for_plus(state):
            toast(page, "Plus açıldı. Teşekkürler!")
        else:
            toast(page, "Ödeme alındı; Plus birkaç dakika içinde açılır.")
        await load()

    async def restore():
        result = await _store(state).restore(ctx["key"], state.user["id"])
        if result.get("error"):
            raise FormError(STORE_ERRORS.get(result["error"], "Satın alımlar alınamadı. Tekrar dene."))
        if not result.get("plus"):
            toast(page, "Bu Google hesabında Plus aboneliği bulunamadı.")
            return
        await _wait_for_plus(state, 20)
        await load()

    def render_buy():
        plans = ctx.get("plans") or {}
        tiles = []
        if "annual" in plans:
            tiles.append(plan_tile("annual", "Yıllık", plans["annual"]["price"], "12 ay, aylık fiyatına göre ~%17 daha uygun"))
        if "monthly" in plans:
            tiles.append(plan_tile("monthly", "Aylık", plans["monthly"]["price"], "Her ay yenilenir"))
        if chosen["plan"] not in plans and plans:
            chosen["plan"] = next(iter(plans))
            return render_buy()
        buy_box.controls = tiles + [
            ft.FilledButton("Plus'a geç", height=52, on_click=guarded(page, buy)),
            muted("Abonelik Google Play üzerinden alınır ve iptal edilene kadar her dönem yenilenir. İptal ve "
                  "yönetim Google Play > Abonelikler'den.", size=11),
            ft.TextButton("Satın alımları geri yükle", on_click=guarded(page, restore)),
        ] if tiles else [muted("Abonelik şu an mağazada görünmüyor. Biraz sonra tekrar dene.", size=13)]
        page.update()

    async def load():
        p = await state.budget.plan()
        ai = p["statement_ai"]
        lines = [ft.Text("Plus üyesisin" if p["plus"] else "Ücretsiz plan", size=18, weight=ft.FontWeight.W_700)]
        if p["plus"] and p.get("expires_at"):
            lines.append(muted(f"Yenileme / bitiş: {fmt_date(p['expires_at'][:10])}", size=13))
        lines.append(muted(f"Bu ay Claude ekstre kontrolü: {ai['remaining']}/{ai['limit']} hak kaldı", size=13))
        cap = p["capture"]
        lines.append(muted(f"Fotoğraf / sesle ekleme: bu ay {cap['remaining']}/{cap['limit']} hak kaldı", size=13))
        status.controls = lines
        ctx["key"] = p.get("store_key") or ""
        if p["plus"]:
            buy_box.controls = [ft.TextButton(
                "Aboneliği Google Play'de yönet", icon=ft.Icons.OPEN_IN_NEW,
                on_click=guarded(page, lambda: ft.UrlLauncher().launch_url(
                    SUBSCRIPTIONS_URL, mode=ft.LaunchMode.EXTERNAL_APPLICATION)))]
        elif not ctx["key"]:
            buy_box.controls = [muted("Abonelik yakında uygulama içinden alınabilecek.", size=13)]
        else:
            buy_box.controls = [ft.ProgressRing(width=20, height=20)]
            page.update()
            try:
                ctx["plans"] = await _store(state).plans(ctx["key"], state.user["id"])
            except Exception:  # noqa: BLE001 - no store on this device (desktop) or Play unreachable
                ctx["plans"] = {}
            render_buy()
            return
        page.update()

    page.run_task(guarded(page, load))
    return ft.View(route="/plus", appbar=ft.AppBar(title=ft.Text("Plus")), padding=16, controls=[ft.ListView([
        card(status),
        card(buy_box),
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
