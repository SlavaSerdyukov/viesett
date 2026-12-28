"""A single, bounded residential cover layout. Never infer a grade from a score."""

import re
from collections.abc import Callable

from viesett.domain.types import EpcLabel

SCALE = ("F", "E", "D", "C", "B", "A", "A+")


def marked_cell(
    width: int, height: int, top: int, row: Callable[[int], bytes]
) -> tuple[int, int, int] | None:
    """Find seven separated cells and one tapered pointer above the bar."""
    if width < 1300 or not 1.38 < height / width < 1.46 or not 0.46 < top / height < 0.62:
        return None
    step = width / 1000
    bar = next(
        (
            y
            for y in range(top + round(9 * step), top + round(46 * step))
            if sum(v < 230 for v in row(y)) > width * 0.71
        ),
        None,
    )
    if bar is None:
        return None
    cells = [
        m.span()
        for m in re.finditer(rb"[\x00-\xe5]+", row(bar + round(10 * step)))
        if m.end() - m.start() > step * 4
    ]
    if len(cells) != 7 or any(
        not 99 * step < right - left < 116 * step or abs(left / step - (106 + i * 112)) > 8
        for i, (left, right) in enumerate(cells)
    ):
        return None
    pointer: list[tuple[int, int]] = []
    for y in range(top + 1, bar):
        hits = list(re.finditer(rb"[\x00-\x37]{2,}", row(y)))
        if len(hits) > 1 or (not hits and pointer):
            return None
        if hits:
            pointer.append(hits[0].span())
    if not 10 * step < len(pointer) < 22 * step:
        return None
    x = sum(pointer[0]) / 2
    widths = [b - a for a, b in pointer]
    if (
        not 12 * step < widths[0] < 21 * step
        or widths[-1] > 0.55 * widths[0]
        or not 0.38 < widths[len(widths) // 2] / widths[0] < 0.8
        or any(abs((a + b) / 2 - x) > 2 * step for a, b in pointer)
        or any(b > a + 1 for a, b in zip(widths, widths[1:], strict=False))
    ):
        return None
    for i, (left, right) in enumerate(cells):
        if left + 9 * step < x < right - 9 * step:
            return i, (left + right) // 2, bar
    return None


def read_scale(
    text: str,
    score_rows: list[int],
    size: tuple[int, int],
    row: Callable[[int], bytes],
    glyph: Callable[[tuple[int, int, int, int], int], tuple[str, int]],
) -> EpcLabel | None:
    if (
        len(score_rows) != 1
        or not re.search(
            r"(?im)^energieprestatiecertificaat\s+residenti[eë]le eenheid\b", text[:600]
        )
        or len(re.findall(r"(?im)^energielabel[ \t]*$", text)) != 1
        or not re.search(r"(?im)^energielabel[ \t]*\n[ \t]*-?\d{1,4}(?:[.,]\d+)?\s+kwh\b", text)
    ):
        return None
    cell = marked_cell(*size, score_rows[0], row)
    if cell is None:
        return None
    index, x, y = cell
    step = size[0] / 1000
    box = (x - round(33 * step), y + round(8 * step), x + round(33 * step), y + round(42 * step))
    # Position is a cross-check only. Read the actual printed glyph twice.
    for threshold in (235, 248):
        value, confidence = glyph(box, threshold)
        if value != SCALE[index] or confidence < 85:
            return None
    return EpcLabel(value)
