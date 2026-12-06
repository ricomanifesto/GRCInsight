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


def _encode_scanline(
    curr: bytes, prev: bytes, filter_type: int, bpp: int = 3
) -> bytes:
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
    bg_rgb: tuple[int, int, int] = (247, 243, 234),
    header_rgb: tuple[int, int, int] = (132, 27, 34),
    plate_base_rgb: tuple[int, int, int] = (62, 92, 66),
    plate_textured: bool = True,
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

    bg_row = make_pixel(bg_rgb) * width
    prev = bytes(width * bpp)
    scanlines: list[bytes] = []

    for y in range(height):
        row = bytearray(bg_row)
        if bpp >= 3 and 118 <= y <= 182 and width >= 1170:
            pix = make_pixel(header_rgb)
            row[892 * bpp : 1170 * bpp] = pix * (1170 - 892)
        if bpp >= 3 and 338 <= y <= 444 and width >= 1086:
            r0, g0, b0 = plate_base_rgb
            for x in range(892, 1086):
                if plate_textured:
                    delta = ((x + y) % 9 - 4) * 5
                else:
                    delta = 0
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


def test_committed_social_preview_satisfies_contract():
    check_site_report.validate_social_preview(check_site_report.SOCIAL_PREVIEW_PNG)


def test_synthetic_valid_preview_passes_all_png_filters(tmp_path: Path):
    target = tmp_path / "social-preview.png"
    target.write_bytes(_build_synthetic_preview_png())
    check_site_report.validate_social_preview(target)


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


def test_rejects_wrong_palette_and_flat_chart_plate(tmp_path: Path):
    cold_bg = tmp_path / "cold-bg.png"
    cold_bg.write_bytes(_build_synthetic_preview_png(bg_rgb=(210, 225, 245)))
    with pytest.raises(SystemExit, match="warm archival paper"):
        check_site_report.validate_social_preview(cold_bg)

    bad_header = tmp_path / "bad-header.png"
    bad_header.write_bytes(_build_synthetic_preview_png(header_rgb=(60, 80, 90)))
    with pytest.raises(SystemExit, match="deep burgundy"):
        check_site_report.validate_social_preview(bad_header)

    olive_plate = tmp_path / "olive-plate.png"
    olive_plate.write_bytes(_build_synthetic_preview_png(plate_base_rgb=(138, 134, 89)))
    with pytest.raises(SystemExit, match="forest/moss green"):
        check_site_report.validate_social_preview(olive_plate)

    flat_moss = tmp_path / "flat-moss.png"
    flat_moss.write_bytes(
        _build_synthetic_preview_png(plate_base_rgb=(62, 92, 66), plate_textured=False)
    )
    with pytest.raises(SystemExit, match="engraving texture variance"):
        check_site_report.validate_social_preview(flat_moss)
