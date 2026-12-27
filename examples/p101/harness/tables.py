"""Strict CSV reading: a row that does not fit its header cannot be trusted, nor can its key."""
import csv
from pathlib import Path


class MalformedTable(ValueError):
    """The header or a row of a CSV file has the wrong shape."""


def read_table(path: Path) -> list[dict[str, str]]:
    """All rows as dicts. A blank or repeated header, or any misfit row, fails the whole read."""
    with open(path, encoding="utf-8", newline="") as f:
        lines = csv.reader(f)
        header = next(lines, [])
        if not header or len(set(header)) != len(header) or not all(h.strip() for h in header):
            raise MalformedTable(f"malformed row 1 in {path.stem}")
        rows = []
        for number, values in enumerate(lines, 2):
            if not values:
                continue
            if len(values) != len(header):
                raise MalformedTable(f"malformed row {number} in {path.stem}")
            rows.append(dict(zip(header, values)))
    return rows
