"""A forgiving parser for any reservation list exported as CSV or Excel.

It recognises common column names (see ``COLUMN_ALIASES``), so most PMS
"reservation list", "arrivals" or "in-house" exports work without a dedicated
parser. A file needs at least a guest name, an arrival date and a departure date.
"""

from __future__ import annotations

from pathlib import Path

from ..models import Reservation
from .base import (
    normalise_header,
    parse_date,
    parse_int,
    parse_money,
    parse_status,
    parse_time,
    read_rows,
)

COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "confirmation": ("confirmation", "confirmation number", "confirmation no", "conf", "conf no",
                      "conf number", "res", "res no", "res number", "reservation", "reservation number",
                      "reservation id", "booking id", "folio"),
    "guest_name": ("guest", "guest name", "name", "full name", "primary guest"),
    "first_name": ("first name", "first"),
    "last_name": ("last name", "last", "surname"),
    "arrival": ("arrival", "arrival date", "arrive", "check in", "check in date", "checkin", "in date"),
    "departure": ("departure", "departure date", "depart", "check out", "check out date", "checkout",
                   "out date"),
    "status": ("status", "reservation status", "res status"),
    "room_number": ("room", "room number", "room no", "rm", "rm no"),
    "room_type": ("room type", "type", "rm type", "room category", "accommodation"),
    "rate": ("rate", "nightly rate", "room rate", "rate amount", "daily rate", "avg rate", "average rate", "adr"),
    "eta": ("eta", "arrival time", "estimated arrival", "est arrival"),
    "source": ("source", "channel", "market", "market segment", "segment", "source of business", "booked via",
                "company", "travel agent"),
    "adults": ("adults", "adult", "guests", "pax", "number of guests"),
    "notes": ("notes", "comments", "remarks", "special requests"),
}


def map_columns(headers: list[str]) -> dict[str, int]:
    """Map our field names to column positions, preferring exact alias matches."""
    normalised = [normalise_header(h) for h in headers]
    mapping: dict[str, int] = {}
    for field, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalised and normalised.index(alias) not in mapping.values():
                mapping[field] = normalised.index(alias)
                break
    return mapping


class GenericParser:
    name = "generic"

    def can_parse(self, path: Path, headers: list[str]) -> bool:
        cols = map_columns(headers)
        has_name = "guest_name" in cols or "last_name" in cols
        return has_name and "arrival" in cols and "departure" in cols

    def parse(self, path: Path) -> list[Reservation]:
        headers, rows = read_rows(path)
        cols = map_columns(headers)

        def cell(row: list, field: str):
            i = cols.get(field)
            return row[i] if i is not None and i < len(row) else None

        reservations: list[Reservation] = []
        for n, row in enumerate(rows, start=1):
            arrival = parse_date(cell(row, "arrival"))
            departure = parse_date(cell(row, "departure"))
            if arrival is None or departure is None:
                continue  # totals rows, page footers, etc.

            name = str(cell(row, "guest_name") or "").strip()
            if not name:
                first = str(cell(row, "first_name") or "").strip()
                last = str(cell(row, "last_name") or "").strip()
                name = f"{first} {last}".strip()

            reservations.append(
                Reservation(
                    confirmation=str(cell(row, "confirmation") or f"{path.stem}-{n}").strip(),
                    guest_name=name or "Unknown guest",
                    arrival=arrival,
                    departure=departure,
                    status=parse_status(cell(row, "status")),
                    room_number=(str(cell(row, "room_number")).strip() or None)
                    if cell(row, "room_number") not in (None, "") else None,
                    room_type=(str(cell(row, "room_type")).strip() or None)
                    if cell(row, "room_type") not in (None, "") else None,
                    rate=parse_money(cell(row, "rate")),
                    eta=parse_time(cell(row, "eta")),
                    source=(str(cell(row, "source")).strip() or None)
                    if cell(row, "source") not in (None, "") else None,
                    adults=parse_int(cell(row, "adults")),
                    notes=(str(cell(row, "notes")).strip() or None)
                    if cell(row, "notes") not in (None, "") else None,
                    source_file=path.name,
                )
            )
        return reservations
