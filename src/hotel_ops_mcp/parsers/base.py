"""The parser interface, plus helpers every parser can reuse.

To support a new PMS, write a class with ``name``, ``can_parse`` and ``parse``,
then add it to ``PARSERS`` in ``parsers/__init__.py``. See CONTRIBUTING.md.
"""

from __future__ import annotations

import csv
import re
from datetime import date, datetime, time
from pathlib import Path
from typing import Iterable, Protocol

from ..models import Reservation, Status


class Parser(Protocol):
    name: str

    def can_parse(self, path: Path, headers: list[str]) -> bool:
        """Return True if this parser understands a file with these headers."""

    def parse(self, path: Path) -> list[Reservation]:
        """Read the file and return its reservations."""


def normalise_header(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def read_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    """Return (headers, rows) for a CSV or Excel file, skipping blank lines.

    Many PMS exports put a title block above the table, so the header row is
    taken to be the first row with at least three non-empty cells.
    """
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover - depends on install
            raise RuntimeError(
                "Reading Excel files needs openpyxl: pip install 'hotel-ops-mcp[excel]'"
            ) from exc
        sheet = load_workbook(path, read_only=True, data_only=True).active
        raw = [["" if v is None else v for v in row] for row in sheet.iter_rows(values_only=True)]
    else:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            raw = list(csv.reader(fh))

    rows = [r for r in raw if any(str(c).strip() for c in r)]
    for i, row in enumerate(rows):
        if sum(1 for c in row if str(c).strip()) >= 3:
            return [str(c).strip() for c in row], rows[i + 1 :]
    return [], []


_DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d-%b-%Y", "%d-%b-%y", "%b %d, %Y", "%Y/%m/%d")


def parse_date(value: object) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    # "2026-12-12 00:00:00" and similar
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return None


def parse_time(value: object) -> time | None:
    if value is None or value == "":
        return None
    if isinstance(value, time):
        return value
    if isinstance(value, datetime):
        return value.time()
    text = str(value).strip().upper().replace(".", "")
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p", "%I %p", "%I%p"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue
    return None


def parse_money(value: object) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("$", "").replace(",", "")
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()")
    try:
        number = float(text)
    except ValueError:
        return None
    return -number if negative else number


def parse_int(value: object) -> int | None:
    number = parse_money(value)
    return None if number is None else int(number)


_STATUS_WORDS: list[tuple[Iterable[str], Status]] = [
    (("cancel", "cxl"), Status.CANCELLED),
    (("no show", "noshow", "no-show", "ns"), Status.NO_SHOW),
    (("checked out", "check out", "checkout", "departed", "co"), Status.CHECKED_OUT),
    (("in house", "in-house", "inhouse", "checked in", "check in", "ci", "arrived"), Status.CHECKED_IN),
    (("reserved", "confirmed", "guaranteed", "due in", "expected", "booked", "tentative", "res"), Status.RESERVED),
]


def parse_status(value: object) -> Status:
    text = normalise_header(str(value or ""))
    if not text:
        return Status.RESERVED
    for words, status in _STATUS_WORDS:
        for word in words:
            w = normalise_header(word)
            if text == w or (len(w) > 3 and w in text):
                return status
    return Status.RESERVED
