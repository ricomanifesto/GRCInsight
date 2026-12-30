"""Bounds on caller-supplied focus areas, which are written into model prompts."""

from typing import Any

MAX_FOCUS_AREAS = 16
MAX_FOCUS_AREA_LENGTH = 128
# Room for every allowed area plus its ", " separator.
MAX_FOCUS_TEXT_LENGTH = MAX_FOCUS_AREAS * (MAX_FOCUS_AREA_LENGTH + 2)


def validate_focus_areas(areas: Any) -> tuple[str, ...]:
    """Accept a short list of short, printable, single-line strings unchanged."""
    if not isinstance(areas, (list, tuple)) or len(areas) > MAX_FOCUS_AREAS:
        raise ValueError(f"focus_areas must be a list of at most {MAX_FOCUS_AREAS} strings")
    for area in areas:
        if (
            not isinstance(area, str)
            or not area.strip()
            or len(area) > MAX_FOCUS_AREA_LENGTH
            or not area.isprintable()
        ):
            raise ValueError(
                "each focus area must be one printable line of "
                f"1 to {MAX_FOCUS_AREA_LENGTH} characters"
            )
    return tuple(areas)
