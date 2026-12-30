"""Draws the app icon (ਵ for Virasat on a saffron-to-deep-blue tile) and writes AppIcon.icns with iconutil.
Usage: python make_icon.py OUT_DIR   (needs Pillow; font = assets/fonts/MuktaMahee-Bold.ttf, OFL)"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1])
S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
grad = Image.new("RGBA", (S, S))
top, bottom = (244, 168, 72), (42, 73, 181)          # the README's saffron and blue
for y in range(S):
    t = y / (S - 1)
    ImageDraw.Draw(grad).line([(0, y), (S, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([80, 80, S - 80, S - 80], radius=190, fill=255)
img.paste(grad, (0, 0), mask)
font = ImageFont.truetype(str(ROOT / "assets/fonts/MuktaMahee-Bold.ttf"), 620)
d = ImageDraw.Draw(img)
box = d.textbbox((0, 0), "ਵ", font=font)
d.text(((S - (box[2] - box[0])) / 2 - box[0], (S - (box[3] - box[1])) / 2 - box[1] - 20), "ਵ", font=font, fill="white")

iconset = out / "AppIcon.iconset"
iconset.mkdir(parents=True, exist_ok=True)
for px in (16, 32, 128, 256, 512):
    img.resize((px, px), Image.LANCZOS).save(iconset / f"icon_{px}x{px}.png")
    img.resize((px * 2, px * 2), Image.LANCZOS).save(iconset / f"icon_{px}x{px}@2x.png")
subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(out / "AppIcon.icns")], check=True)
img.save(out / "AppIcon.png")
print("icon:", out / "AppIcon.icns")
