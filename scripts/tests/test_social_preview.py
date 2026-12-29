"""Pure-stdlib contract tests for site/static/social-preview.png validation."""

from __future__ import annotations

from pathlib import Path
import struct
import sys
import zlib

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "agent"))

import check_site_report  # noqa: E402


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I4s", len(data), chunk_type) + data + struct.pack(">I", crc)


def _paeth(left: int, up: int, up_left: int) -> int:
    estimate = left + up - up_left
    dist_left = abs(estimate - left)
    dist_up = abs(estimate - up)
    dist_up_left = abs(estimate - up_left)
    if dist_left <= dist_up and dist_left <= dist_up_left:
        return left
    if dist_up <= dist_up_left:
        return up
    return up_left


def _encode_scanline(curr: bytes, prev: bytes, filter_type: int, bpp: int = 3) -> bytes:
    stride = len(curr)
    out = bytearray(stride + 1)
    out[0] = filter_type
    if filter_type == 0:
        out[1:] = curr
    elif filter_type == 1:
        for i in range(bpp):
            out[1 + i] = curr[i]
        for i in range(bpp, stride):
            out[1 + i] = (curr[i] - curr[i - bpp]) & 0xFF
    elif filter_type == 2:
        for i in range(stride):
            out[1 + i] = (curr[i] - prev[i]) & 0xFF
    elif filter_type == 3:
        for i in range(bpp):
            out[1 + i] = (curr[i] - (prev[i] >> 1)) & 0xFF
        for i in range(bpp, stride):
            out[1 + i] = (curr[i] - ((curr[i - bpp] + prev[i]) >> 1)) & 0xFF
    elif filter_type == 4:
        for i in range(bpp):
            out[1 + i] = (curr[i] - prev[i]) & 0xFF
        for i in range(bpp, stride):
            out[1 + i] = (
                curr[i] - _paeth(curr[i - bpp], prev[i], prev[i - bpp])
            ) & 0xFF
    else:
        raise ValueError(f"unsupported filter {filter_type}")
    return bytes(out)


def _build_synthetic_preview_png(
    *,
    width: int = 1280,
    height: int = 640,
    color_type: int = 2,
    interlace: int = 0,
    pad_bytes: int = 25_000,
) -> bytes:
    bpp = 3 if color_type == 2 else 4 if color_type == 6 else 1
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, interlace)

    def make_pixel(rgb: tuple[int, int, int]) -> bytes:
        if bpp == 3:
            return bytes(rgb)
        if bpp == 4:
            return bytes((*rgb, 255))
        return b"\x00"

    bg_row = make_pixel((247, 243, 234)) * width
    prev = bytes(width * bpp)
    scanlines: list[bytes] = []

    for y in range(height):
        row = bytearray(bg_row)
        if bpp >= 3 and 118 <= y <= 182 and width >= 1170:
            pix = make_pixel((132, 27, 34))
            row[892 * bpp : 1170 * bpp] = pix * (1170 - 892)
        if bpp >= 3 and 338 <= y <= 444 and width >= 1086:
            r0, g0, b0 = 62, 92, 66
            for x in range(892, 1086):
                delta = ((x + y) % 9 - 4) * 5
                pix = make_pixel(
                    (
                        max(0, min(255, r0 + delta)),
                        max(0, min(255, g0 + delta)),
                        max(0, min(255, b0 + delta)),
                    )
                )
                start = x * bpp
                row[start : start + bpp] = pix

        curr = bytes(row)
        filter_type = y % 5 if bpp >= 3 else 0
        scanlines.append(_encode_scanline(curr, prev, filter_type, bpp))
        prev = curr

    compressed = zlib.compress(b"".join(scanlines), level=1)
    chunks = [
        check_site_report.PNG_SIGNATURE,
        _png_chunk(b"IHDR", ihdr),
    ]
    if pad_bytes > 0:
        chunks.append(_png_chunk(b"tEXt", b"note\x00" + (b"x" * pad_bytes)))
    chunks.append(_png_chunk(b"IDAT", compressed))
    chunks.append(_png_chunk(b"IEND", b""))
    return b"".join(chunks)


def test_rejects_missing_or_wrong_size_file(tmp_path: Path):
    missing = tmp_path / "missing.png"
    with pytest.raises(SystemExit, match="missing social preview"):
        check_site_report.validate_social_preview(missing)

    tiny = tmp_path / "tiny.png"
    tiny.write_bytes(_build_synthetic_preview_png(pad_bytes=0))
    with pytest.raises(SystemExit, match="byte size"):
        check_site_report.validate_social_preview(tiny, min_bytes=50_000)


def test_rejects_corrupt_signature_and_crc(tmp_path: Path):
    bad_sig = tmp_path / "bad-sig.png"
    bad_sig.write_bytes(b"NOTAPNG" + b"\x00" * 25_000)
    with pytest.raises(SystemExit, match="PNG signature"):
        check_site_report.validate_social_preview(bad_sig)

    valid = bytearray(_build_synthetic_preview_png())
    # Flip a byte inside the IHDR CRC field (bytes 29..32).
    valid[30] ^= 0xFF
    bad_crc = tmp_path / "bad-crc.png"
    bad_crc.write_bytes(bytes(valid))
    with pytest.raises(SystemExit, match="invalid CRC"):
        check_site_report.validate_social_preview(bad_crc)


def test_rejects_wrong_dimensions_palette_mode_and_interlace(tmp_path: Path):
    wrong_dim = tmp_path / "wrong-dim.png"
    wrong_dim.write_bytes(_build_synthetic_preview_png(width=1200, height=630))
    with pytest.raises(SystemExit, match="dimensions must be 1280x640"):
        check_site_report.validate_social_preview(wrong_dim)

    indexed = tmp_path / "indexed.png"
    indexed.write_bytes(_build_synthetic_preview_png(color_type=3))
    with pytest.raises(SystemExit, match="8-bit RGB or RGBA"):
        check_site_report.validate_social_preview(indexed)

    interlaced = tmp_path / "interlaced.png"
    interlaced.write_bytes(_build_synthetic_preview_png(interlace=1))
    with pytest.raises(SystemExit, match="non-interlaced"):
        check_site_report.validate_social_preview(interlaced)


def test_brand_asset_contract_rejects_drift_and_invalid_formats(tmp_path: Path):
    base_kwargs = {
        "site_icon_svg": tmp_path / "site-icon.svg",
        "asset_icon_svg": tmp_path / "asset-icon.svg",
        "site_favicon_ico": tmp_path / "site-favicon.ico",
        "asset_favicon_ico": tmp_path / "asset-favicon.ico",
        "site_apple_touch_icon": tmp_path / "site-apple.png",
        "asset_apple_touch_icon": tmp_path / "asset-apple.png",
        "lockup_light": tmp_path / "lockup-light.png",
        "lockup_dark": tmp_path / "lockup-dark.png",
        "site_social_preview": tmp_path / "site-preview.png",
        "asset_social_preview": tmp_path / "asset-preview.png",
    }

    def reset_valid() -> None:
        icon_bytes = check_site_report.SITE_ICON_SVG.read_bytes()
        base_kwargs["site_icon_svg"].write_bytes(icon_bytes)
        base_kwargs["asset_icon_svg"].write_bytes(icon_bytes)
        ico_bytes = check_site_report.SITE_FAVICON_ICO.read_bytes()
        base_kwargs["site_favicon_ico"].write_bytes(ico_bytes)
        base_kwargs["asset_favicon_ico"].write_bytes(ico_bytes)
        apple_bytes = check_site_report.SITE_APPLE_TOUCH_ICON_PNG.read_bytes()
        base_kwargs["site_apple_touch_icon"].write_bytes(apple_bytes)
        base_kwargs["asset_apple_touch_icon"].write_bytes(apple_bytes)
        base_kwargs["lockup_light"].write_bytes(
            check_site_report.ASSET_LOCKUP_LIGHT_PNG.read_bytes()
        )
        base_kwargs["lockup_dark"].write_bytes(
            check_site_report.ASSET_LOCKUP_DARK_PNG.read_bytes()
        )
        preview_bytes = check_site_report.SOCIAL_PREVIEW_PNG.read_bytes()
        base_kwargs["site_social_preview"].write_bytes(preview_bytes)
        base_kwargs["asset_social_preview"].write_bytes(preview_bytes)

    reset_valid()
    check_site_report.validate_brand_assets(**base_kwargs)

    bad_ico = b"\x00\x00\x01\x00\x01\x00"
    base_kwargs["site_favicon_ico"].write_bytes(bad_ico)
    base_kwargs["asset_favicon_ico"].write_bytes(bad_ico)
    with pytest.raises(SystemExit, match="3-image ICO header"):
        check_site_report.validate_brand_assets(**base_kwargs)

    reset_valid()
    rgba_apple = _build_synthetic_preview_png(
        width=180, height=180, color_type=6, pad_bytes=0
    )
    base_kwargs["site_apple_touch_icon"].write_bytes(rgba_apple)
    base_kwargs["asset_apple_touch_icon"].write_bytes(rgba_apple)
    with pytest.raises(SystemExit, match="180x180 8-bit RGB IHDR"):
        check_site_report.validate_brand_assets(**base_kwargs)

    reset_valid()
    bad_lockup = _build_synthetic_preview_png(
        width=440, height=88, color_type=6, pad_bytes=0
    )
    base_kwargs["lockup_light"].write_bytes(bad_lockup)
    with pytest.raises(SystemExit, match="880x176 8-bit RGBA IHDR"):
        check_site_report.validate_brand_assets(**base_kwargs)

    reset_valid()
    base_kwargs["asset_social_preview"].write_bytes(b"stale")
    with pytest.raises(SystemExit, match="social-preview.png does not match"):
        check_site_report.validate_brand_assets(**base_kwargs)


def test_brand_assets_validates_staged_site_only_layout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    staged_static = tmp_path / "site" / "static"
    staged_static.mkdir(parents=True)
    staged_icon = staged_static / "icon.svg"
    staged_ico = staged_static / "favicon.ico"
    staged_apple = staged_static / "apple-touch-icon.png"

    staged_icon.write_bytes(check_site_report.SITE_ICON_SVG.read_bytes())
    staged_ico.write_bytes(check_site_report.SITE_FAVICON_ICO.read_bytes())
    staged_apple.write_bytes(check_site_report.SITE_APPLE_TOUCH_ICON_PNG.read_bytes())

    missing_assets_dir = tmp_path / "assets" / "images"
    assert not missing_assets_dir.exists()

    monkeypatch.setattr(check_site_report, "ASSETS_IMAGES_DIR", missing_assets_dir)
    monkeypatch.setattr(check_site_report, "SITE_ICON_SVG", staged_icon)
    monkeypatch.setattr(check_site_report, "SITE_FAVICON_ICO", staged_ico)
    monkeypatch.setattr(check_site_report, "SITE_APPLE_TOUCH_ICON_PNG", staged_apple)

    check_site_report.validate_brand_assets()

    staged_icon.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><rect fill="#ef4444"/></svg>',
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="missing required brand mark token"):
        check_site_report.validate_brand_assets()

    staged_icon.unlink()
    with pytest.raises(SystemExit, match="missing brand asset: icon.svg"):
        check_site_report.validate_brand_assets()
