"""
Generates a simple tray icon image programmatically using Pillow
so no external icon file is needed.
"""
from PIL import Image, ImageDraw, ImageFont


def make_tray_image(size: int = 64) -> Image.Image:
    img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Circle background
    margin = 2
    draw.ellipse(
        [margin, margin, size - margin, size - margin],
        fill=(124, 58, 237),  # purple
    )

    # Letter "AI" centred
    try:
        fnt = ImageFont.truetype("arialbd.ttf", size // 3)
    except OSError:
        fnt = ImageFont.load_default()

    text = "AI"
    bbox = draw.textbbox((0, 0), text, font=fnt)
    tw   = bbox[2] - bbox[0]
    th   = bbox[3] - bbox[1]
    draw.text(
        ((size - tw) / 2, (size - th) / 2 - 2),
        text, fill=(255, 255, 255), font=fnt,
    )

    return img
