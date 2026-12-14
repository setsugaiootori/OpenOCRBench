#!/usr/bin/env python3
"""
Generate a crisp 1200x630 Open Graph social preview card for OpenOCRBench.

Renders at 2x resolution (2400x1260) and downsamples with LANCZOS for sharp
anti-aliased typography and archival hairline geometry.

Usage:
    uv run --with pillow python pipeline/generate_og.py
"""

from __future__ import annotations

import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "public" / "og-card.png"

S = 2  # Supersampling scale factor
W, H = 1200 * S, 630 * S

# Archival warm paper + deep slate + cobalt palette
BG_PAPER = "#F7F4EC"
GRID_LINE = "#E7E2D6"
INK_SLATE = "#0F172A"
INK_BODY = "#334155"
INK_MUTED = "#475569"
COBALT = "#1D4ED8"
COBALT_LIGHT = "#DBEAFE"
COBALT_BRIGHT = "#2563EB"
EMERALD = "#059669"
EMERALD_SOFT = "#D1FAE5"
EMERALD_DOT = "#34D399"
CARD_BG = "#FFFFFF"
CARD_BORDER = "#D8D3C5"
CARD_SHADOW = "#E5E0D2"
FOOTER_TEXT = "#CBD5E1"
FOOTER_ACCENT = "#93C5FD"


def load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def get_fonts() -> dict[str, ImageFont.FreeTypeFont | ImageFont.ImageFont]:
    win = r"C:\Windows\Fonts"
    sans_bold = [
        os.path.join(win, "segoeuib.ttf"),
        os.path.join(win, "arialbd.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    sans_reg = [
        os.path.join(win, "segoeui.ttf"),
        os.path.join(win, "arial.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    mono_bold = [
        os.path.join(win, "consolab.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    ]
    mono_reg = [
        os.path.join(win, "consola.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ]

    return {
        "brand": load_font(sans_bold, 30 * S),
        "badge": load_font(mono_bold, 14 * S),
        "eyebrow": load_font(mono_bold, 14 * S),
        "h1": load_font(sans_bold, 49 * S),
        "sub": load_font(sans_reg, 20 * S),
        "card_tag": load_font(mono_bold, 12 * S),
        "card_num": load_font(sans_bold, 46 * S),
        "card_unit": load_font(mono_bold, 13 * S),
        "card_title": load_font(sans_bold, 18 * S),
        "card_desc": load_font(sans_reg, 14 * S),
        "footer": load_font(mono_reg, 14 * S),
        "footer_bold": load_font(mono_bold, 14 * S),
    }


def draw_brand_mark(draw: ImageDraw.ImageDraw, x: int, y: int, size: int) -> None:
    """Draw the OpenOCRBench favicon mark crisply at arbitrary scale."""
    u = size / 36.0
    draw.rounded_rectangle([x, y, x + size, y + size], radius=int(8 * u), fill=INK_SLATE)
    # Paper sheet with folded corner
    sheet = [
        (x + 9 * u, y + 7 * u),
        (x + 21 * u, y + 7 * u),
        (x + 27 * u, y + 13 * u),
        (x + 27 * u, y + 29 * u),
        (x + 9 * u, y + 29 * u),
    ]
    draw.polygon(sheet, fill="#FAF9F6")
    fold = [
        (x + 21 * u, y + 7 * u),
        (x + 27 * u, y + 13 * u),
        (x + 21 * u, y + 13 * u),
    ]
    draw.polygon(fold, fill="#CBD5E1")
    # Text bars
    draw.rounded_rectangle(
        [x + 12 * u, y + 15 * u, x + 24 * u, y + 17 * u], radius=int(1 * u), fill=COBALT
    )
    draw.rounded_rectangle(
        [x + 12 * u, y + 19.5 * u, x + 20.5 * u, y + 21.5 * u], radius=int(1 * u), fill="#334155"
    )
    draw.rounded_rectangle(
        [x + 12 * u, y + 24 * u, x + 22.5 * u, y + 26 * u], radius=int(1 * u), fill="#64748B"
    )
    # Cobalt OCR scan beam
    draw.rounded_rectangle(
        [x + 6.5 * u, y + 17.4 * u, x + 29.5 * u, y + 19.0 * u],
        radius=int(0.8 * u),
        fill=COBALT_BRIGHT,
    )


def text_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> float:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def generate() -> Path:
    img = Image.new("RGB", (W, H), BG_PAPER)
    draw = ImageDraw.Draw(img)
    f = get_fonts()

    # 1. Subtle archival blueprint grid
    step = 28 * S
    for gx in range(0, W, step):
        draw.line([(gx, 0), (gx, H)], fill=GRID_LINE, width=1)
    for gy in range(0, H, step):
        draw.line([(0, gy), (W, gy)], fill=GRID_LINE, width=1)

    # 2. Top cobalt editorial rule
    draw.rectangle([0, 0, W, 6 * S], fill=COBALT)

    margin_x = 64 * S
    right_x = W - margin_x

    # 3. Top Header Row: Brand mark + Wordmark + L4 Hardware Pill
    brand_y = 42 * S
    draw_brand_mark(draw, margin_x, brand_y, 44 * S)

    word_x = margin_x + 58 * S
    word_y = brand_y + 4 * S
    draw.text((word_x, word_y), "OpenOCR", font=f["brand"], fill=INK_SLATE)
    w_open = text_width(draw, "OpenOCR", f["brand"])
    draw.text((word_x + w_open, word_y), "Bench", font=f["brand"], fill=COBALT)

    # Hardware pill on the right
    pill_text = "NVIDIA L4 24GB · VERIFIED RUNS"
    pw = text_width(draw, pill_text, f["badge"])
    pill_pad_x = 18 * S
    dot_space = 16 * S
    pill_w = int(pw + pill_pad_x * 2 + dot_space)
    pill_h = 36 * S
    pill_x0 = right_x - pill_w
    pill_y0 = brand_y + 4 * S
    draw.rounded_rectangle(
        [pill_x0, pill_y0, right_x, pill_y0 + pill_h],
        radius=pill_h // 2,
        fill=INK_SLATE,
    )
    dot_r = 4 * S
    dot_cx = pill_x0 + pill_pad_x + dot_r
    dot_cy = pill_y0 + pill_h // 2
    draw.ellipse(
        [dot_cx - dot_r, dot_cy - dot_r, dot_cx + dot_r, dot_cy + dot_r],
        fill=EMERALD_DOT,
    )
    draw.text(
        (dot_cx + dot_r + 8 * S, pill_y0 + 11 * S),
        pill_text,
        font=f["badge"],
        fill="#F8FAFC",
    )

    # 4. Hero Headline & Subtitle
    eyebrow_y = 114 * S
    draw.text(
        (margin_x, eyebrow_y),
        "INDEPENDENT DOCUMENT AI & OCR BENCHMARK SUITE",
        font=f["eyebrow"],
        fill=COBALT,
    )

    h1_y1 = 140 * S
    h1_y2 = 198 * S
    draw.text((margin_x, h1_y1), "10 Open-Source OCR Engines", font=f["h1"], fill=INK_SLATE)
    prefix = "Benchmarked on "
    draw.text((margin_x, h1_y2), prefix, font=f["h1"], fill=INK_SLATE)
    w_pref = text_width(draw, prefix, f["h1"])
    draw.text((margin_x + w_pref, h1_y2), "NVIDIA L4", font=f["h1"], fill=COBALT)

    sub_y = 266 * S
    draw.text(
        (margin_x, sub_y),
        "4 real enterprise PDFs  ·  Verbatim Markdown diff lab  ·  Commercial license audit",
        font=f["sub"],
        fill=INK_MUTED,
    )

    # 5. Three High-Signal Metric Cards
    cards = [
        {
            "accent": COBALT,
            "tag_bg": COBALT_LIGHT,
            "tag_fg": COBALT,
            "tag": "SCANNED NDA · 150 DPI",
            "metric": "98.7%",
            "unit": "",
            "metric_fg": COBALT,
            "title": "Chandra 2 & dots.ocr",
            "desc": "98.72% / 98.68% · 100% Table Cells",
        },
        {
            "accent": EMERALD,
            "tag_bg": EMERALD_SOFT,
            "tag_fg": "#047857",
            "tag": "LOWEST VLM PEAK VRAM",
            "metric": "2.22",
            "unit": "GB VRAM",
            "metric_fg": EMERALD,
            "title": "PaddleOCR-VL-1.8 (0.96B)",
            "desc": "Apache-2.0 · 41/41 Table Cells · #1 ZH",
        },
        {
            "accent": INK_SLATE,
            "tag_bg": "#E2E8F0",
            "tag_fg": INK_SLATE,
            "tag": "100% LOCAL IN-BROWSER",
            "metric": "0 KB",
            "unit": "UPLOADED",
            "metric_fg": INK_SLATE,
            "title": "Zero-Upload Browser Tool",
            "desc": "PDF → Markdown + PII Redactor",
        },
    ]

    card_y0 = 324 * S
    card_h = 194 * S
    gap = 22 * S
    total_w = right_x - margin_x
    card_w = (total_w - 2 * gap) // 3

    for i, c in enumerate(cards):
        cx0 = margin_x + i * (card_w + gap)
        cx1 = cx0 + card_w
        cy1 = card_y0 + card_h

        # Soft shadow
        draw.rounded_rectangle(
            [cx0, card_y0 + 4 * S, cx1, cy1 + 4 * S],
            radius=14 * S,
            fill=CARD_SHADOW,
        )
        # Card surface
        draw.rounded_rectangle(
            [cx0, card_y0, cx1, cy1],
            radius=14 * S,
            fill=CARD_BG,
            outline=CARD_BORDER,
            width=1 * S,
        )
        # Crisp top accent stripe
        draw.rounded_rectangle(
            [cx0 + 18 * S, card_y0 + 14 * S, cx0 + 74 * S, card_y0 + 19 * S],
            radius=3 * S,
            fill=c["accent"],
        )

        # Tag pill
        tx = cx0 + 20 * S
        ty = card_y0 + 30 * S
        tw = text_width(draw, c["tag"], f["card_tag"])
        draw.rounded_rectangle(
            [tx, ty, tx + tw + 16 * S, ty + 23 * S],
            radius=6 * S,
            fill=c["tag_bg"],
        )
        draw.text((tx + 8 * S, ty + 5 * S), c["tag"], font=f["card_tag"], fill=c["tag_fg"])

        # Hero metric
        my = card_y0 + 62 * S
        draw.text((tx, my), c["metric"], font=f["card_num"], fill=c["metric_fg"])
        if c["unit"]:
            mw = text_width(draw, c["metric"], f["card_num"])
            draw.text(
                (tx + mw + 10 * S, my + 28 * S),
                c["unit"],
                font=f["card_unit"],
                fill=EMERALD,
            )

        # Card Title & Description
        draw.text((tx, card_y0 + 128 * S), c["title"], font=f["card_title"], fill=INK_SLATE)
        draw.text((tx, card_y0 + 156 * S), c["desc"], font=f["card_desc"], fill=INK_MUTED)

    # 6. Bottom Deep Slate Footer Strip
    footer_y0 = 556 * S
    draw.rectangle([0, footer_y0, W, H], fill=INK_SLATE)
    draw.line([(0, footer_y0), (W, footer_y0)], fill="#1E293B", width=2)

    footer_left = "PaddleOCR-VL · olmOCR-2 · Chandra 2 · dots.ocr · GLM-OCR · DeepSeek-OCR · Docling · MinerU · Marker"
    footer_font = load_font(
        [
            os.path.join(r"C:\Windows\Fonts", "segoeui.ttf"),
            os.path.join(r"C:\Windows\Fonts", "arial.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ],
        12 * S,
    )
    draw.text((margin_x, footer_y0 + 29 * S), footer_left, font=footer_font, fill=FOOTER_TEXT)

    footer_right = "EN / ZH Bilingual  ·  openocrbench"
    frw = text_width(draw, footer_right, f["footer_bold"])
    draw.text(
        (right_x - frw, footer_y0 + 28 * S),
        footer_right,
        font=f["footer_bold"],
        fill=FOOTER_ACCENT,
    )

    # Downsample to exact 1200x630
    final_img = img.resize((1200, 630), Image.Resampling.LANCZOS)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    final_img.save(OUT_PATH, format="PNG", optimize=True)
    return OUT_PATH


if __name__ == "__main__":
    out = generate()
    size_kb = out.stat().st_size / 1024
    with Image.open(out) as check:
        print(f"Generated {out} ({check.size[0]}x{check.size[1]}, {size_kb:.1f} KB)")
