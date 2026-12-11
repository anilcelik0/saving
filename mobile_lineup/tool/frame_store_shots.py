"""
Frames device screenshots for the Play Store listing: 1080x1920 (9:16) on the Kum ground, a caption on top, the
phone screen (status and navigation bars cut off) below with rounded corners and a soft shadow.

    python tool/frame_store_shots.py IN_DIR [OUT_DIR]

IN_DIR holds s1_home.png ... from integration_test/store_shots_test.dart; OUT_DIR defaults to
docs/store/lineup/screenshots.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FONT = ROOT / "mobile_lineup/assets/google_fonts/SpaceGrotesk-Bold.ttf"
W, H = 1080, 1920
BG, INK, ORANGE = (0xF6, 0xF1, 0xE8), (0x1E, 0x1B, 0x16), (0xE8, 0x70, 0x1F)
STATUS, NAV = 80, 66  # device pixels cut from the top (status bar) and bottom (gesture bar)

# file stem -> caption (the last word in orange)
CAPTIONS = {
    "s2_timeline": "Kartı doğru yere|yerleştir",
    "s4_streak": "Yukarıda mı,|aşağıda mı?",
    "s5_daily": "Her sabah yeni|bulmaca",
    "s3_preview": "Her kartın bir|hikâyesi var",
    "s6_decks": "Yüzlerce deste,|hep senin",
    "s1_home": "Bilgini sıraya|koy",
}


def caption(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> None:
    lines = text.split("|")
    y = 96
    for i, line in enumerate(lines):
        last = i == len(lines) - 1
        words = line.rsplit(" ", 1) if last and " " in line else [line]
        width = draw.textlength(line, font=font)
        x = (W - width) / 2
        if last and len(words) == 1:  # a one-word last line: all orange
            draw.text((x, y), line, font=font, fill=ORANGE)
        elif len(words) == 2:  # last word of the caption in orange
            head = words[0] + " "
            draw.text((x, y), head, font=font, fill=INK)
            draw.text((x + draw.textlength(head, font=font), y), words[1], font=font, fill=ORANGE)
        else:
            draw.text((x, y), line, font=font, fill=INK)
        y += 92


def frame(src: Path, text: str) -> Image.Image:
    shot = Image.open(src).convert("RGB")
    shot = shot.crop((0, STATUS, shot.width, shot.height - NAV))
    top = 330
    height = H - top - 60
    width = round(shot.width * height / shot.height)
    shot = shot.resize((width, height), Image.LANCZOS)

    canvas = Image.new("RGB", (W, H), BG)
    x = (W - width) // 2
    radius = 44
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).rounded_rectangle((x, top + 14, x + width, top + height + 14), radius, fill=90)
    shadow = shadow.filter(ImageFilter.GaussianBlur(28))
    canvas.paste(Image.new("RGB", (W, H), (0xC9, 0xBE, 0xAB)), (0, 0), shadow)
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width, height), radius, fill=255)
    canvas.paste(shot, (x, top), mask)
    caption(ImageDraw.Draw(canvas), text, ImageFont.truetype(str(FONT), 80))
    return canvas


def main() -> None:
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs/store/lineup/screenshots"
    out.mkdir(parents=True, exist_ok=True)
    for n, (stem, text) in enumerate(CAPTIONS.items(), 1):
        path = src / f"{stem}.png"
        if not path.exists():
            print(f"missing {path.name}")
            continue
        target = out / f"{n}_{stem.split('_', 1)[1]}.png"
        frame(path, text).save(target, optimize=True)
        print(f"{target.name}")


if __name__ == "__main__":
    main()
