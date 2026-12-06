#!/usr/bin/env python3
"""Generate the deterministic 1280x640 editorial social preview PNG."""

from __future__ import annotations

import argparse
import hashlib
import math
from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = REPO_ROOT / "site" / "static" / "social-preview.png"

WIDTH_1X = 1280
HEIGHT_1X = 640
SCALE = 2
WIDTH = WIDTH_1X * SCALE
HEIGHT = HEIGHT_1X * SCALE

PAPER_RGB = (247, 243, 234)  # #F7F3EA
SHEET_RGB = (250, 246, 236)  # #FAF6EC
SHEET_BORDER_RGB = (220, 212, 196)  # #DCD4C4
DEEP_INK_RGB = (19, 42, 30)  # #132A1E
BODY_INK_RGB = (29, 36, 32)  # #1D2420
BURGUNDY_RGB = (132, 27, 34)  # #841B22
LINE_PRIMARY_RGB = (39, 81, 58)  # #27513A
LINE_MUTED_RGB = (53, 72, 60)  # #35483C
PLATE_BORDER_RGB = (30, 46, 34)

# 5-stop moss color ramp: #DFE3D3 -> #A6B79C -> #5D765D -> #223225 -> #090D0A
MOSS_RAMP: tuple[tuple[float, tuple[int, int, int]], ...] = (
    (0.00, (223, 227, 211)),
    (0.25, (166, 183, 156)),
    (0.50, (93, 118, 93)),
    (0.75, (34, 50, 37)),
    (1.00, (9, 13, 10)),
)

SERIF_CANDIDATES: tuple[tuple[str, int], ...] = (
    ("/System/Library/Fonts/Supplemental/Georgia.ttf", 0),
    ("/System/Library/Fonts/Supplemental/Times New Roman.ttf", 0),
    ("/System/Library/Fonts/Times.ttc", 0),
    ("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf", 0),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 0),
)

SANS_CANDIDATES: tuple[tuple[str, int], ...] = (
    ("/System/Library/Fonts/HelveticaNeue.ttc", 0),
    ("/System/Library/Fonts/Helvetica.ttc", 0),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", 0),
    ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", 0),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0),
)


def _s(value: float) -> int:
    return int(round(value * SCALE))


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _load_font(
    candidates: tuple[tuple[str, int], ...], size_1x: float
) -> ImageFont.FreeTypeFont:
    pixel_size = _s(size_1x)
    for font_path, face_index in candidates:
        path = Path(font_path)
        if path.is_file():
            return ImageFont.truetype(str(path), size=pixel_size, index=face_index)
    raise RuntimeError("No suitable system TrueType font found for social preview rendering")


def _sample_moss_ramp(t: float) -> tuple[int, int, int]:
    pos = _clamp(t, 0.0, 1.0)
    for idx in range(len(MOSS_RAMP) - 1):
        t0, c0 = MOSS_RAMP[idx]
        t1, c1 = MOSS_RAMP[idx + 1]
        if pos <= t1:
            local = (pos - t0) / (t1 - t0)
            return (
                int(round(c0[0] + (c1[0] - c0[0]) * local)),
                int(round(c0[1] + (c1[1] - c0[1]) * local)),
                int(round(c0[2] + (c1[2] - c0[2]) * local)),
            )
    return MOSS_RAMP[-1][1]


def _draw_tracked_text(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
    tracking_px: float,
) -> None:
    cursor = float(x)
    for index, char in enumerate(text):
        draw.text((int(round(cursor)), y), char, font=font, fill=fill)
        advance = font.getlength(char)
        if index + 1 < len(text):
            cursor += advance + tracking_px


def _create_cotton_paper_canvas(
    width: int, height: int, base_rgb: tuple[int, int, int], seed: int
) -> Image.Image:
    """Create warm archival paper with deterministic ~1.2% cotton-fiber micro-grain."""
    rng = random.Random(seed)
    # Build a 256x256 seamless cotton-fiber tile and stamp it across the 2x canvas
    # so the texture reads tactile while keeping PNG compression compact.
    tile_size = 256
    r0, g0, b0 = base_rgb
    row_bias = [rng.uniform(-1.1, 1.1) for _ in range(tile_size)]
    col_bias = [rng.uniform(-0.8, 0.8) for _ in range(tile_size)]

    tile_bytes = bytearray(tile_size * tile_size * 3)
    offset = 0
    for ty in range(tile_size):
        rb = row_bias[ty]
        for tx in range(tile_size):
            # ~1.2% warm cotton fiber amplitude (~3.0 levels out of 255)
            grain = rng.gauss(0.0, 2.0) + rb * 0.65 + col_bias[tx] * 0.45
            warm_shift = rng.uniform(-0.4, 0.4)
            r = int(_clamp(round(r0 + grain + warm_shift), 0, 255))
            g = int(_clamp(round(g0 + grain * 0.96), 0, 255))
            b = int(_clamp(round(b0 + grain * 0.90 - warm_shift), 0, 255))
            tile_bytes[offset] = r
            tile_bytes[offset + 1] = g
            tile_bytes[offset + 2] = b
            offset += 3

    tile = Image.frombytes("RGB", (tile_size, tile_size), bytes(tile_bytes))
    canvas = Image.new("RGB", (width, height), base_rgb)
    for y in range(0, height, tile_size):
        for x in range(0, width, tile_size):
            canvas.paste(tile, (x, y))
    return canvas


def _render_moss_engraving_plate(width_1x: int, height_1x: int) -> Image.Image:
    """Render a 3-layer diagonal intaglio engraving plate over the 5-stop moss ramp."""
    w = _s(width_1x)
    h = _s(height_1x)
    pixels = bytearray(w * h * 3)

    # Layer 1: primary -32 deg parallel intaglio grooves (9px period at 1x)
    theta1 = math.radians(-32.0)
    sin1 = math.sin(theta1)
    cos1 = math.cos(theta1)

    # Layer 2: secondary +58 deg cross-hatch in darker tonal zone (9px period at 1x)
    theta2 = math.radians(58.0)
    sin2 = math.sin(theta2)
    cos2 = math.cos(theta2)

    two_pi = 2.0 * math.pi
    inv_period = two_pi / 9.0
    inv_stipple_y = two_pi / 3.0
    inv_stipple_x = two_pi / 4.5

    offset = 0
    for ly in range(h):
        py = ly / SCALE
        v = py / height_1x
        stipple_row = math.sin(py * inv_stipple_y)
        for lx in range(w):
            px = lx / SCALE
            u = px / width_1x

            # Bias ramp into the 35%-82% dark-moss range (#7E947A -> #5D765D -> #223225)
            # oriented from lighter sage-moss upper-right to deep forest lower-left.
            base_t = 0.40 + 0.36 * (0.58 * (1.0 - u) + 0.42 * v)

            # Layer 1: primary -32 deg parallel intaglio grooves with subtle burin ripple
            undulation = 0.28 * math.sin(px * 0.08 + py * 0.05)
            s1 = -px * sin1 + py * cos1 + undulation
            phase1 = s1 * inv_period
            groove1 = math.sin(phase1) - 0.26 * math.cos(2.0 * phase1)
            delta1 = 0.115 * groove1

            # Layer 2: secondary +58 deg cross-hatch stronger in the darker zone
            shadow_weight = _clamp((base_t - 0.43) / 0.31, 0.14, 1.0)
            s2 = -px * sin2 + py * cos2
            phase2 = s2 * inv_period
            groove2 = math.sin(phase2) - 0.18 * math.cos(2.0 * phase2)
            delta2 = 0.072 * shadow_weight * groove2

            # Layer 3: fine horizontal stipple modulation
            stipple = stipple_row * (0.62 + 0.38 * math.sin(px * inv_stipple_x + 0.7))
            delta3 = 0.030 * stipple

            tone = _clamp(base_t + delta1 + delta2 + delta3, 0.30, 0.84)
            r, g, b = _sample_moss_ramp(tone)
            pixels[offset] = r
            pixels[offset + 1] = g
            pixels[offset + 2] = b
            offset += 3

    return Image.frombytes("RGB", (w, h), bytes(pixels))


def render_social_preview() -> Image.Image:
    """Render the 1280x640 RGB social preview via 2x supersampling."""
    canvas = _create_cotton_paper_canvas(WIDTH, HEIGHT, PAPER_RGB, seed=20261206)
    draw = ImageDraw.Draw(canvas)

    kicker_font = _load_font(SERIF_CANDIDATES, 40)
    headline_font = _load_font(SERIF_CANDIDATES, 67)
    subhead_font = _load_font(SANS_CANDIDATES, 31)
    domain_font = _load_font(SANS_CANDIDATES, 24)

    # Left editorial column (x: 62..780)
    left_x = _s(62)

    # Kicker: GRCINSIGHT in tracked serif capitals (~0.14em)
    _draw_tracked_text(
        draw,
        x=left_x,
        y=_s(112),
        text="GRCINSIGHT",
        font=kicker_font,
        fill=DEEP_INK_RGB,
        tracking_px=_s(40 * 0.14),
    )

    # Top burgundy rule (y = 186, 3px thick, x: 62..754)
    draw.rectangle(
        [_s(62), _s(186), _s(754), _s(189)],
        fill=BURGUNDY_RGB,
    )

    # Editorial serif headline (y = 238, tight tracking -0.025em)
    _draw_tracked_text(
        draw,
        x=left_x,
        y=_s(238),
        text="GRC Intelligence Report",
        font=headline_font,
        fill=DEEP_INK_RGB,
        tracking_px=_s(-67 * 0.024),
    )

    # Subhead (y = 368, line-height ~1.45 -> second line at y = 413)
    draw.text(
        (left_x, _s(368)),
        "Regulatory and security intelligence",
        font=subhead_font,
        fill=BODY_INK_RGB,
    )
    draw.text(
        (left_x, _s(413)),
        "for audit-ready decisions",
        font=subhead_font,
        fill=BODY_INK_RGB,
    )

    # Bottom dark forest-ink rule (y = 518, 2.5px thick, x: 62..660)
    draw.rectangle(
        [_s(62), _s(518), _s(660), _s(520.5)],
        fill=BODY_INK_RGB,
    )

    # Canonical public domain (y = 546)
    draw.text(
        (left_x, _s(546)),
        "grcinsight.ricomanifesto.com",
        font=domain_font,
        fill=BODY_INK_RGB,
    )

    # Right report-sheet illustration (x: 860..1202, y: 86..560)
    # 1. Offset burgundy shadow block
    draw.rectangle(
        [_s(874), _s(102), _s(1216), _s(574)],
        fill=BURGUNDY_RGB,
    )

    # 2. Raised cotton-paper sheet with subtle 1px border
    sheet_w = 1202 - 860
    sheet_h = 560 - 86
    sheet_surface = _create_cotton_paper_canvas(
        _s(sheet_w), _s(sheet_h), SHEET_RGB, seed=20261207
    )
    canvas.paste(sheet_surface, (_s(860), _s(86)))
    draw.rectangle(
        [_s(860), _s(86), _s(1202), _s(560)],
        outline=SHEET_BORDER_RGB,
        width=_s(1),
    )

    # 3. Top burgundy header block inside sheet + thin rule below
    draw.rectangle(
        [_s(892), _s(118), _s(1170), _s(182)],
        fill=BURGUNDY_RGB,
    )
    draw.rectangle(
        [_s(892), _s(202), _s(1170), _s(204.5)],
        fill=BURGUNDY_RGB,
    )

    # 4. Simulated briefing lines (y: 226..312, 5 horizontal rules, 3.5px thick)
    briefing_y_positions = (226, 247.5, 269, 290.5, 312)
    full_line_span = 1170 - 892
    for idx, line_y in enumerate(briefing_y_positions):
        end_x = 1170 if idx < 4 else 892 + full_line_span * 0.65
        color = LINE_PRIMARY_RGB if idx % 2 == 0 else LINE_MUTED_RGB
        draw.rectangle(
            [_s(892), _s(line_y), _s(end_x), _s(line_y + 3.5)],
            fill=color,
        )

    # 5. Moss intaglio engraving chart plate (x: 892..1086, y: 338..444)
    plate_x0, plate_y0 = 892, 338
    plate_w, plate_h = 1086 - 892, 444 - 338
    plate = _render_moss_engraving_plate(plate_w, plate_h)
    canvas.paste(plate, (_s(plate_x0), _s(plate_y0)))
    draw.rectangle(
        [_s(plate_x0), _s(plate_y0), _s(1086), _s(444)],
        outline=PLATE_BORDER_RGB,
        width=_s(0.75),
    )

    # Crisp #FAF6EC baseline + 7 ascending/varied vertical bars inside plate
    # Peak bar top stays at y=370 so y: 348..365 showcases unobstructed engraving.
    baseline_y = 432
    draw.rectangle(
        [_s(902), _s(baseline_y), _s(1076), _s(baseline_y + 2)],
        fill=SHEET_RGB,
    )
    bar_heights = (15, 21, 31, 44, 43, 62, 42)
    bar_width = 7.5
    bar_start_x = 916.85
    bar_step_x = 22.8
    for idx, bar_h in enumerate(bar_heights):
        bx0 = bar_start_x + idx * bar_step_x
        bx1 = bx0 + bar_width
        by0 = baseline_y - bar_h
        draw.rectangle(
            [_s(bx0), _s(by0), _s(bx1), _s(baseline_y)],
            fill=SHEET_RGB,
        )

    # 7 aligned short horizontal sidebar rules to the right of the chart plate
    sidebar_top_y = 342.0
    sidebar_step_y = 15.8
    for idx in range(7):
        sy = sidebar_top_y + idx * sidebar_step_y
        color = LINE_PRIMARY_RGB if idx % 2 == 0 else LINE_MUTED_RGB
        draw.rectangle(
            [_s(1108), _s(sy), _s(1170), _s(sy + 3.5)],
            fill=color,
        )

    # 6. Footer briefing lines inside sheet (y: 468..528, 4 horizontal rules)
    footer_y_positions = (468, 488, 508, 528)
    for idx, line_y in enumerate(footer_y_positions):
        end_x = 1170 if idx < 3 else 892 + full_line_span * 0.58
        color = LINE_PRIMARY_RGB if idx % 2 == 0 else LINE_MUTED_RGB
        draw.rectangle(
            [_s(892), _s(line_y), _s(end_x), _s(line_y + 3.5)],
            fill=color,
        )

    return canvas.resize((WIDTH_1X, HEIGHT_1X), Image.Resampling.LANCZOS)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate the GRCInsight 1280x640 social preview PNG."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Destination PNG path (default: site/static/social-preview.png)",
    )
    args = parser.parse_args()

    image = render_social_preview()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    image.save(args.output, format="PNG", optimize=True, compress_level=9)

    raw_bytes = args.output.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()
    print(
        f"generated {args.output} ({image.width}x{image.height}, "
        f"{image.mode}, {len(raw_bytes)} bytes, sha256={digest})"
    )


if __name__ == "__main__":
    main()
