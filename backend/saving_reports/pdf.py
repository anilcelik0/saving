"""
Monthly summary as a one-page A4 PDF (reportlab), laid out like the "Aylık özet PDF" design: header band, KPI tiles,
category donut, 6-month bars, this month vs. last month per category, funds, assets / net worth, the assistant's
last answer for the month and a footer. Drawn in the design's pixel grid (794 x 1123) scaled to A4 points.
"""

import io
import re
from decimal import ROUND_HALF_UP, Decimal
from functools import cache
from pathlib import Path

from django.utils import timezone
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from saving_budget.models import Category, Kind
from saving_budget.services import month_bounds
from saving_invest.models import Fund
from saving_invest.services import fund_state

from .models import AssistantMessage
from .services import category_breakdown, monthly_trend, wealth_history

W, H = 794, 1123
SCALE = A4[0] / W
MARGIN = 48
MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
PALETTE = ["#14B8A6", "#F59E0B", "#6366F1", "#EC4899", "#0EA5E9", "#84CC16"]
OTHER = "#94A3B8"
INK, MUTED, LINE, SOFT = HexColor("#0F172A"), HexColor("#475569"), HexColor("#E2E8F0"), HexColor("#F1F5F9")
TEAL, TEAL_DARK, TEAL_SOFT = HexColor("#0F766E"), HexColor("#134E4A"), HexColor("#CCFBF1")
GREEN, RED, ORANGE = HexColor("#15803D"), HexColor("#B91C1C"), HexColor("#C2410C")
INCOME_BAR, EXPENSE_BAR = HexColor("#14B8A6"), HexColor("#FDBA74")
FONT_DIRS = ("/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts")
FONTS = (("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"), ("arial.ttf", "arialbd.ttf"))


@cache
def _fonts() -> tuple[str, str, str]:
    """(regular, bold, currency sign): DejaVu in the image (apt fonts-dejavu-core); Helvetica + 'TL' as a fallback."""
    for folder in FONT_DIRS:
        for regular, bold in FONTS:
            if (Path(folder) / regular).exists() and (Path(folder) / bold).exists():
                pdfmetrics.registerFont(TTFont("Body", str(Path(folder) / regular)))
                pdfmetrics.registerFont(TTFont("Body-Bold", str(Path(folder) / bold)))
                face = pdfmetrics.getFont("Body").face
                return "Body", "Body-Bold", "₺" if 0x20BA in face.charToGlyph else "TL"
    return "Helvetica", "Helvetica-Bold", "TL"


def _num(value) -> str:
    whole = int(Decimal(value or 0).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return f"{whole:,}".replace(",", ".")


def _drawable(text: str) -> str:
    """Drop what the PDF font has no glyph for (emoji in the assistant's answer would print as empty boxes)."""
    regular = _fonts()[0]
    if regular == "Helvetica":
        return text.encode("latin-1", "ignore").decode("latin-1")
    glyphs = pdfmetrics.getFont(regular).face.charToGlyph
    return re.sub(r" {2,}", " ", "".join(ch for ch in text if ch in "\n\t" or ord(ch) in glyphs))


def _plain_text(markdown: str) -> str:
    """Assistant answer without markdown marks, as Paragraph markup (bold kept)."""
    text = _drawable(markdown).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"^\s*#+\s*", "", text, flags=re.M)
    text = re.sub(r"^\s*[-*]\s+", "• ", text, flags=re.M)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = text.replace("*", "")
    text = re.sub(r"\n{2,}", "<br/>", text.strip()).replace("\n", "<br/>")
    return text if len(text) <= 900 else text[:900].rsplit(" ", 1)[0] + " …"


class Page:
    """Thin canvas wrapper: top-left origin in design pixels."""

    def __init__(self, c: canvas.Canvas):
        self.c = c
        self.regular, self.bold, self.tl = _fonts()

    def y(self, top):
        return H - top

    def money(self, value, sign=False) -> str:
        prefix = ("+" if value > 0 else "−" if value < 0 else "") if sign else ("−" if value < 0 else "")
        return f"{prefix}{_num(abs(value))} {self.tl}"

    def rect(self, x, top, w, h, fill=None, stroke=None, radius=0):
        c = self.c
        c.setFillColor(fill or INK)
        if stroke is not None:
            c.setStrokeColor(stroke)
            c.setLineWidth(1)
        args = (x, self.y(top + h), w, h)
        kwargs = {"stroke": int(stroke is not None), "fill": int(fill is not None)}
        c.roundRect(*args, radius, **kwargs) if radius else c.rect(*args, **kwargs)

    def text(self, x, top, value, size=11, color=INK, bold=False, align="left"):
        c = self.c
        c.setFont(self.bold if bold else self.regular, size)
        c.setFillColor(color)
        baseline = self.y(top + size)  # `top` = top of the line box
        {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align](x, baseline, value)

    def fit(self, value, size, width, bold=False) -> str:
        font = self.bold if bold else self.regular
        if pdfmetrics.stringWidth(value, font, size) <= width:
            return value
        while value and pdfmetrics.stringWidth(value + "…", font, size) > width:
            value = value[:-1]
        return value + "…"

    def paragraph(self, x, top, width, markup, size=11, color=INK, leading=1.55) -> float:
        style = ParagraphStyle("p", fontName=self.regular, fontSize=size, leading=size * leading, textColor=color)
        pdfmetrics.registerFontFamily(self.regular, normal=self.regular, bold=self.bold, italic=self.regular,
                                      boldItalic=self.bold)
        p = Paragraph(markup, style)
        _, height = p.wrapOn(self.c, width, 400)
        p.drawOn(self.c, x, self.y(top + height))
        return height


def _change(now, prev):
    if not prev:
        return None
    return int(((now - prev) / prev * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def summary_data(user, year: int, month: int) -> dict:
    trend = monthly_trend(user, year, month, 6)
    breakdown = category_breakdown(user, Kind.EXPENSE, year, month, 1)
    colors = dict(Category.objects.filter(user=user).exclude(color="").values_list("id", "color"))
    wealth = wealth_history(user, year, month, 1)["points"]
    funds = [(f, fund_state(f)) for f in Fund.objects.filter(user=user).prefetch_related("entries__asset")
             .order_by("-is_default", "name")]
    answer = (AssistantMessage.objects.filter(user=user, month=f"{year:04d}-{month:02d}",
                                              role=AssistantMessage.Role.ASSISTANT,
                                              status=AssistantMessage.Status.DONE)
              .order_by("-created_at").values_list("text", flat=True).first())
    return {"trend": trend, "breakdown": breakdown, "colors": colors, "wealth": wealth[-1] if wealth else None,
            "funds": funds, "answer": answer}


def render_summary_pdf(user, year: int, month: int) -> bytes:
    data = summary_data(user, year, month)
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4, pageCompression=1)
    c.setTitle(f"Bütçe Defteri · {MONTHS[month - 1]} {year}")
    c.setAuthor("Bütçe Defteri")
    c.scale(SCALE, SCALE)
    p = Page(c)
    _header(p, year, month)
    _kpis(p, data["trend"])
    _category_donut(p, data["breakdown"], data["colors"], top=236)
    _six_months(p, data["trend"], top=236)
    bottom = _category_compare(p, data["breakdown"], data["colors"], top=458)
    bottom = _funds_and_assets(p, data["funds"], data["wealth"], top=bottom + 20)
    _assistant(p, data["answer"], top=bottom + 20)
    _footer(p)
    c.showPage()
    c.save()
    return buffer.getvalue()


# ---------------------------------------------------------------- parts
def _header(p: Page, year, month):
    p.rect(0, 0, W, 120, fill=TEAL)
    white = HexColor("#FFFFFF")
    p.text(MARGIN, 34, "BÜTÇE DEFTERİ · AYLIK ÖZET", 12, HexColor("#CCE4E1"))
    p.text(MARGIN, 56, f"{MONTHS[month - 1]} {year}", 34, white, bold=True)
    first, last = month_bounds(year, month)
    p.text(W - MARGIN, 66, f"{first.day}–{last.day} {MONTHS[month - 1]} {year}", 12, HexColor("#CCE4E1"), align="right")
    p.text(W - MARGIN, 84, "Hazırlanma: " + timezone.localdate().strftime("%d.%m.%Y"), 12, HexColor("#CCE4E1"),
           align="right")


def _kpis(p: Page, trend):
    now = trend["months"][-1]
    prev = trend["months"][-2] if len(trend["months"]) > 1 else None
    gap = 12
    width = (W - 2 * MARGIN - 3 * gap) / 4
    expense_change = _change(now["expense"], prev["expense"]) if prev else None
    tiles = [
        ("Gelir", p.money(now["income"]), GREEN, f"geçen ay {p.money(prev['income'])}" if prev else ""),
        ("Gider", p.money(now["expense"]), RED, f"geçen ay {p.money(prev['expense'])}" if prev else ""),
        ("Net", p.money(now["net"], sign=True), INK, "bu ay kalan"),
    ]
    for i, (label, value, color, sub) in enumerate(tiles):
        x = MARGIN + i * (width + gap)
        p.rect(x, 144, width, 72, stroke=LINE, fill=HexColor("#FFFFFF"), radius=12)
        p.text(x + 14, 156, label, 11, MUTED)
        if label == "Gider" and expense_change:  # spending up = orange, down = green
            p.text(x + width - 14, 156, f"{'↑' if expense_change > 0 else '↓'} %{abs(expense_change)}", 11,
                   ORANGE if expense_change > 0 else GREEN, bold=True, align="right")
        p.text(x + 14, 173, p.fit(value, 20, width - 28, bold=True), 20, color, bold=True)
        p.text(x + 14, 199, p.fit(sub, 10, width - 28), 10, MUTED)
    x = MARGIN + 3 * (width + gap)
    p.rect(x, 144, width, 72, fill=TEAL_SOFT, radius=12)
    p.text(x + 14, 156, "Birikim oranı", 11, TEAL_DARK)
    rate = now["saving_rate"]
    p.text(x + 14, 173, f"%{_num(rate)}" if rate is not None else "–", 20, TEAL_DARK, bold=True)
    average = trend["averages"]["saving_rate"]
    if average is not None:
        p.text(x + 14, 199, f"{trend['averages']['months']} ay ort. %{_num(average)}", 10, TEAL_DARK)


def _box(p: Page, x, top, w, h, title):
    p.rect(x, top, w, h, stroke=LINE, fill=HexColor("#FFFFFF"), radius=14)
    p.text(x + 16, top + 16, title, 14, INK, bold=True)


def _slices(breakdown, colors, count=6):
    items = [i for i in breakdown["items"] if i["amount"] > 0]
    shown = items if len(items) <= count else items[:count - 1]
    rows = [(i["name"], colors.get(i["category"]) or PALETTE[n % len(PALETTE)], i["amount"])
            for n, i in enumerate(shown)]
    rest = sum((i["amount"] for i in items[len(shown):]), Decimal(0))
    if rest:
        rows.append(("Diğer", OTHER, rest))
    return rows


def _category_donut(p: Page, breakdown, colors, top):
    width = (W - 2 * MARGIN - 20) / 2
    x = MARGIN
    _box(p, x, top, width, 200, "Kategorilere göre gider")
    rows = _slices(breakdown, colors)
    total = sum((r[2] for r in rows), Decimal(0))
    cx, cy, radius = x + 16 + 65, top + 48 + 65, 52
    c = p.c
    c.setLineWidth(19)
    if not total:
        c.setStrokeColor(LINE)
        c.circle(cx, p.y(cy), radius, stroke=1, fill=0)
        p.text(x + 160, top + 100, "Bu ay gider yok.", 11, MUTED)
        return
    start = 90.0
    for _, color, amount in rows:
        extent = float(amount / total) * 360
        path = c.beginPath()
        path.arc(cx - radius, p.y(cy) - radius, cx + radius, p.y(cy) + radius, start, -max(extent - 1.2, 0.5))
        c.setStrokeColor(HexColor(color))
        c.drawPath(path, stroke=1, fill=0)
        start -= extent
    p.text(cx, cy - 8, p.fit(p.money(total), 11, 70, bold=True), 11, INK, bold=True, align="center")
    lx, ly = x + 160, top + 50
    for name, color, amount in rows:
        p.rect(lx, ly + 3, 8, 8, fill=HexColor(color), radius=2)
        p.text(lx + 14, ly, p.fit(name, 11, 100), 11, INK)
        p.text(x + width - 16, ly, p.money(amount), 11, MUTED, align="right")
        ly += 22


def _six_months(p: Page, trend, top):
    width = (W - 2 * MARGIN - 20) / 2
    x = MARGIN + width + 20
    _box(p, x, top, width, 200, "Son 6 ay: gelir ve gider")
    months = trend["months"]
    peak = max([max(m["income"], m["expense"]) for m in months] + [Decimal(1)])
    col = (width - 32) / len(months)
    base, height = top + 160, 110
    for i, m in enumerate(months):
        mid = x + 16 + col * i + col / 2
        for offset, value, color in ((-11.5, m["income"], INCOME_BAR), (1.5, m["expense"], EXPENSE_BAR)):
            h = float(value / peak) * height
            if h > 0:
                p.rect(mid + offset, base - h, 10, h, fill=color, radius=min(3, h / 2))
        label = MONTHS[int(m["month"][5:7]) - 1][:3]
        p.text(mid, base + 4, label, 10, INK if i == len(months) - 1 else MUTED, bold=i == len(months) - 1,
               align="center")
    p.rect(x + 16, base + 22, 8, 8, fill=INCOME_BAR, radius=2)
    p.text(x + 28, base + 20, "Gelir", 10, MUTED)
    p.rect(x + 70, base + 22, 8, 8, fill=EXPENSE_BAR, radius=2)
    p.text(x + 82, base + 20, "Gider", 10, MUTED)


def _category_compare(p: Page, breakdown, colors, top) -> float:
    p.text(MARGIN, top, "Kategoriler: bu ay ve geçen ay", 14, INK, bold=True)
    items = [i for i in breakdown["items"] if i["amount"] > 0 or i["previous"] > 0][:6]
    if not items:
        p.text(MARGIN, top + 26, "Bu ay ve geçen ay gider yok.", 11, MUTED)
        return top + 44
    peak = max([max(i["amount"], i["previous"]) for i in items] + [Decimal(1)])
    bar_x, bar_w = MARGIN + 130, W - 2 * MARGIN - 130 - 170
    row = top + 26
    for n, item in enumerate(items):
        color = HexColor(colors.get(item["category"]) or PALETTE[n % len(PALETTE)])
        p.text(MARGIN, row, p.fit(item["name"], 11, 120, bold=True), 11, INK, bold=True)
        p.rect(bar_x, row, bar_w, 14, fill=SOFT, radius=4)
        w = float(item["amount"] / peak) * bar_w
        if w > 0:
            p.rect(bar_x, row, w, 14, fill=color, radius=min(4, w / 2))
        if item["previous"] > 0:
            p.rect(bar_x + float(item["previous"] / peak) * bar_w - 1, row - 2, 2, 18, fill=INK)
        p.text(W - MARGIN - 70, row + 1, p.money(item["amount"]), 11, INK, align="right")
        change = _change(item["amount"], item["previous"])
        if change is None:
            label, tone = ("yeni", MUTED) if item["amount"] else ("", MUTED)
        else:
            label = (f"↑ %{change}" if change > 0 else f"↓ %{-change}" if change < 0 else "%0")
            tone = ORANGE if change > 5 else GREEN if change < -5 else MUTED
        p.text(W - MARGIN, row + 1, label, 11, tone, align="right")
        row += 22
    p.text(MARGIN, row + 2, "Siyah çizgi: geçen ayın tutarı.", 10, MUTED)
    return row + 16


def _funds_and_assets(p: Page, funds, wealth, top) -> float:
    width = (W - 2 * MARGIN - 20) / 2
    shown = funds[:4]
    height = max(196, 52 + 40 * max(len(shown), 1))
    _box(p, MARGIN, top, width, height, "Fonlar")
    row = top + 48
    if not shown:
        p.text(MARGIN + 16, row, "Henüz fon yok.", 11, MUTED)
    for fund, state in shown:
        target = fund.target_amount
        info = (f"{_num(state['value'])} / {p.money(target)} · %{_num(state['progress_pct'])}" if target
                else p.money(state["value"]))
        p.text(MARGIN + 16, row, p.fit(fund.name, 11, width / 2 - 20, bold=True), 11, INK, bold=True)
        p.text(MARGIN + width - 16, row, info, 11, INK, align="right")
        p.rect(MARGIN + 16, row + 18, width - 32, 8, fill=LINE, radius=4)
        share = float(state["progress_pct"] or 0) / 100 if target else 0
        if share > 0:
            p.rect(MARGIN + 16, row + 18, max((width - 32) * share, 8), 8, fill=TEAL, radius=4)
        row += 40

    x = MARGIN + width + 20
    _box(p, x, top, width, height, "Varlıklar")
    if wealth is None:
        p.text(x + 16, top + 48, "Bu ay için veri yok.", 11, MUTED)
        return top + height
    lines = [("Hesaplar", wealth["cash"]), ("Altın / döviz", wealth["assets_value"]),
             ("Vadeli mevduat", wealth["deposits_value"]), ("Diğer yatırımlar", wealth["manual_value"]),
             ("Fonlar", wealth["funds_value"])]
    row = top + 46
    for label, value in lines:
        p.text(x + 16, row, label, 11, MUTED)
        p.text(x + width - 16, row, p.money(value), 11, INK, align="right")
        row += 20
    p.c.setStrokeColor(LINE)
    p.c.setLineWidth(1)
    p.c.line(x + 16, p.y(row + 2), x + width - 16, p.y(row + 2))
    p.text(x + 16, row + 10, "Net varlık", 11, INK, bold=True)
    p.text(x + width - 16, row + 10, p.money(wealth["net_worth"]), 11, INK, bold=True, align="right")
    return top + height


def _assistant(p: Page, answer, top):
    if not answer:
        return
    room = H - 60 - top - 16
    if room < 60:
        return
    width = W - 2 * MARGIN
    markup = "<b>Asistanın yorumu.</b> " + _plain_text(answer)
    style_size = 11
    probe = Paragraph(markup, ParagraphStyle("probe", fontName=p.regular, fontSize=style_size,
                                             leading=style_size * 1.55))
    _, needed = probe.wrap(width - 70, 1000)
    while needed > room - 32 and style_size > 8:
        style_size -= 0.5
        probe = Paragraph(markup, ParagraphStyle("probe", fontName=p.regular, fontSize=style_size,
                                                 leading=style_size * 1.45))
        _, needed = probe.wrap(width - 70, 1000)
    height = min(needed, room - 32) + 32
    p.rect(MARGIN, top, width, height, fill=HexColor("#F6F7F9"), radius=14)
    _sparkle(p, MARGIN + 18, top + 16)
    p.paragraph(MARGIN + 52, top + 16, width - 70, markup, style_size, INK,
                leading=1.55 if style_size == 11 else 1.45)


def _sparkle(p: Page, x, top):
    """The design's star icon, a four-point star drawn as a polygon."""
    c = p.c
    c.setFillColor(TEAL)
    path = c.beginPath()
    cx, cy, big, small = x + 11, p.y(top + 11), 11, 3.2
    points = [(0, big), (small, small), (big, 0), (small, -small), (0, -big), (-small, -small), (-big, 0),
              (-small, small)]
    path.moveTo(cx + points[0][0], cy + points[0][1])
    for dx, dy in points[1:]:
        path.lineTo(cx + dx, cy + dy)
    path.close()
    c.drawPath(path, stroke=0, fill=1)


def _footer(p: Page):
    c = p.c
    c.setStrokeColor(LINE)
    c.setLineWidth(1)
    c.line(0, p.y(H - 46), W, p.y(H - 46))
    p.text(MARGIN, H - 32, "Bütçe Defteri · appmanager.com.tr", 10, MUTED)
    p.text(W - MARGIN, H - 32, "Altın/döviz ve fon değerleri tahminidir · Yorum yapay zekâ ile üretilmiştir, "
           "tavsiye değildir.", 9, MUTED, align="right")
