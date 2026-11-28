"""Draws this app's icon with Pillow (dev-only: pip install pillow). Run: python scripts/make_icon.py"""
import math  # noqa: F401
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
S = 1024


def base(top, bottom):
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    grad = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / (S - 1)
        gd.line([(0, y), (S, y)], fill=tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)) + (255,))
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([52, 66, S - 36, S - 26], radius=210, fill=(0, 0, 0, 120))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(20)))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([44, 44, S - 44, S - 44], radius=210, fill=255)
    img.paste(grad, (0, 0), mask)
    return img


def save(img, svg, pkg):
    a = ROOT / "assets"
    a.mkdir(exist_ok=True)
    img.save(a / "icon-1024.png")
    img.resize((512, 512), Image.LANCZOS).save(a / "icon.png")
    img.save(a / "icon.icns")
    img.save(a / "icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    (a / "icon.svg").write_text(svg)
    static = ROOT / pkg / "static" / "assets"
    static.mkdir(parents=True, exist_ok=True)
    shutil.copy(a / "icon.png", static / "icon.png")

img = base((84, 46, 140), (34, 18, 70))
d = ImageDraw.Draw(img)
# camera body
d.rounded_rectangle([190, 330, 834, 760], radius=60, fill=(245, 242, 252, 255))
d.rounded_rectangle([380, 260, 620, 350], radius=26, fill=(245, 242, 252, 255))
d.ellipse([372, 400, 652, 680], fill=(50, 30, 90, 255))
d.ellipse([430, 458, 594, 622], fill=(120, 190, 255, 255))
# crack across the lens (damage)
d.line([(440, 470), (500, 530), (480, 570), (560, 610)], fill=(255, 255, 255, 255), width=12)
# price tag
d.polygon([(640, 650), (860, 650), (930, 740), (860, 830), (640, 830)], fill=(255, 196, 61, 255))
d.ellipse([850, 725, 880, 755], fill=(84, 46, 140, 255))
d.text((668, 690), "$", fill=(60, 30, 90, 255), font_size=120)
svg = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1024 1024'><defs><linearGradient id='g' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#542e8c'/><stop offset='1' stop-color='#221246'/></linearGradient></defs>
<rect x='44' y='44' width='936' height='936' rx='210' fill='url(#g)'/><rect x='190' y='330' width='644' height='430' rx='60' fill='#f5f2fc'/><rect x='380' y='260' width='240' height='90' rx='26' fill='#f5f2fc'/>
<circle cx='512' cy='540' r='140' fill='#321e5a'/><circle cx='512' cy='540' r='82' fill='#78beff'/><polyline points='440,470 500,530 480,570 560,610' stroke='#fff' stroke-width='12' fill='none'/>
<polygon points='640,650 860,650 930,740 860,830 640,830' fill='#ffc43d'/><text x='668' y='800' font-size='120' font-family='sans-serif' fill='#3c1e5a'>$</text></svg>"""

save(img, svg, "claimestimator")
print("icons written to", ROOT / "assets")
