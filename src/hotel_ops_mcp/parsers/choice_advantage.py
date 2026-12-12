"""Parsers for choiceADVANTAGE (SkyTouch) CSV exports, used by Choice Hotels brands.

How to export (Run → Reports, tick "Generate report as .CSV file", then Submit):

- **In House List**        → guests staying tonight, with room numbers
- **Future Reservations**  → upcoming arrivals (set From/To Arrival Date)
- **Hotel Statistics**     → official occupancy, ADR, RevPAR and revenue, with last year

The PMS names every export ``report.csv``; that's fine, these parsers recognise
each report by its columns.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..models import HotelStats, Reservation, Status
from .base import normalise_header, parse_date, parse_int, parse_money, read_rows


def _index(headers: list[str]) -> dict[str, int]:
    return {normalise_header(h): i for i, h in enumerate(headers) if h}


def _cell(row: list, idx: dict[str, int], name: str) -> str:
    i = idx.get(normalise_header(name))
    if i is None or i >= len(row):
        return ""
    return str(row[i]).strip()


def _guest_name(raw: str) -> str:
    # choiceADVANTAGE writes "Last, First" or "Last,First"
    if "," in raw:
        last, _, first = raw.partition(",")
        return f"{first.strip()} {last.strip()}".strip()
    return raw.strip()


def _clean(value: str) -> str | None:
    return value.rstrip("*").strip() or None


class ChoiceAdvantageInHouse:
    """The In House List report (reportId 30) exported as CSV."""

    name = "choice_advantage_in_house"
    snapshot = True  # only the newest export is used
    _required = {"room", "account", "guest name", "arrive", "depart", "rate code", "gtd", "balance"}

    def can_parse(self, path: Path, headers: list[str]) -> bool:
        return self._required <= set(_index(headers))

    def parse(self, path: Path) -> list[Reservation]:
        headers, rows = read_rows(path)
        idx = _index(headers)
        out: list[Reservation] = []
        for row in rows:
            arrival = parse_date(_cell(row, idx, "Arrive"))
            departure = parse_date(_cell(row, idx, "Depart"))
            account = _cell(row, idx, "Account")
            if not (arrival and departure and account):
                continue
            out.append(Reservation(
                confirmation=account,
                guest_name=_guest_name(_cell(row, idx, "Guest Name")) or "Unknown guest",
                arrival=arrival,
                departure=departure,
                status=Status.CHECKED_IN,
                room_number=_cell(row, idx, "Room") or None,
                room_type=_cell(row, idx, "Type") or None,
                rate=parse_money(_cell(row, idx, "Rate")),
                rate_code=_clean(_cell(row, idx, "Rate Code")),
                source=_cell(row, idx, "Source") or None,
                market=_cell(row, idx, "Market") or None,
                adults=parse_int(_cell(row, idx, "Adults")),
                notes=_cell(row, idx, "Confirmation Notes") or None,
                source_file=path.name,
            ))
        return out


class ChoiceAdvantageFutureReservations:
    """The Future Reservations report (reportId 117) exported as CSV."""

    name = "choice_advantage_future_reservations"
    snapshot = True
    _required = {"account", "guest name", "arrival", "departure", "rate plan package", "room rate", "guarantee"}

    def can_parse(self, path: Path, headers: list[str]) -> bool:
        return self._required <= set(_index(headers))

    def parse(self, path: Path) -> list[Reservation]:
        headers, rows = read_rows(path)
        idx = _index(headers)
        out: list[Reservation] = []
        for row in rows:
            arrival = parse_date(_cell(row, idx, "Arrival"))
            departure = parse_date(_cell(row, idx, "Departure"))
            account = _cell(row, idx, "Account")
            if not (arrival and departure and account):
                continue
            source = _cell(row, idx, "Source") or _cell(row, idx, "Guest Tracking") or None
            if not source and _cell(row, idx, "User ID").upper() == "CRS":
                source = "CRS"
            out.append(Reservation(
                confirmation=account,
                guest_name=_guest_name(_cell(row, idx, "Guest Name")) or "Unknown guest",
                arrival=arrival,
                departure=departure,
                status=Status.RESERVED,
                room_type=_cell(row, idx, "Room Type") or None,
                rate=parse_money(_cell(row, idx, "Room Rate")),  # "SRD" (varying rates) -> None
                rate_code=_clean(_cell(row, idx, "Rate Plan / Package")),
                source=source,
                market=_cell(row, idx, "Market") or None,
                source_file=path.name,
            ))
        return out


# ---- Hotel Statistics ----------------------------------------------------------

_DATE_SUFFIX = re.compile(r"_\d{1,2}/\d{1,2}/\d{4}$")
_RANGE = re.compile(r"Date Range:\s*(\S+)\s*-\s*(\S+)")
_LY = "_Last Year Range"

_STAT_COLUMNS = {
    "total_rooms": "Room Statistics_Total Rooms",
    "out_of_order": "Room Statistics_Out Of Order",
    "rooms_available": "Rooms Available to Sell",
    "rooms_occupied": "Total Occupied Rooms",
    "comp_rooms": "Comp Rooms",
    "occupancy": "Occupancy Statistics_Occ% of Total Available Rooms",
    "adr": "Occupancy Statistics_ADR for Total Revenue Rooms",
    "revpar": "Occupancy Statistics_RevPar",
    "room_revenue": "Total Room Revenue",
    "other_revenue": "Other Revenue",
    "total_revenue": "Total Revenue",
    "arrivals": "Today's Activity_Arrived With Reservations",
    "walk_ins": "Today's Activity_Walk Ins",
    "no_shows": "Today's Activity_No Shows",
    "cancellations": "Today's Activity_Cancellations for Today's Arrivals",
    "departures": "Today's Activity_Checked Out Today",
    "adults": "Guest Statistics_Number of Adults",
    "children": "Guest Statistics_Number of Children",
}
# Last-year columns for Total Rooms / Out Of Order put the suffix in the middle.
_LY_SPECIAL = {
    "total_rooms": "Room Statistics_Last Year Range_Total Rooms",
    "out_of_order": "Room Statistics_Last Year Range_Out Of Order",
}
_INTS = {"total_rooms", "out_of_order", "rooms_available", "rooms_occupied", "comp_rooms", "arrivals",
         "walk_ins", "no_shows", "cancellations", "departures", "adults", "children"}


def _year_earlier(d):
    try:
        return d.replace(year=d.year - 1)
    except ValueError:  # 29 February
        return d.replace(year=d.year - 1, day=28)


def _stat_value(field: str, text: str):
    if text == "":
        return None
    if field == "occupancy":
        number = parse_money(text.replace("%", ""))
        return None if number is None else number / 100
    if field in _INTS:
        return parse_int(text)
    return parse_money(text)


class ChoiceAdvantageHotelStatistics:
    """The Hotel Statistics report (reportId 10) exported as CSV: one header row, one value row."""

    name = "choice_advantage_hotel_statistics"

    def can_parse(self, path: Path, headers: list[str]) -> bool:
        return bool(headers) and headers[0].startswith("Date Range:") and any(
            h.startswith("Occupancy Statistics_") for h in headers
        )

    def parse_stats(self, path: Path) -> list[HotelStats]:
        headers, rows = read_rows(path)
        match = _RANGE.search(headers[0]) if headers else None
        if not match or not rows:
            return []
        start, end = parse_date(match.group(1)), parse_date(match.group(2))
        if not (start and end):
            return []
        keys = [_DATE_SUFFIX.sub("", h) for h in headers]
        values = {k: str(v).strip() for k, v in zip(keys, rows[0])}

        this_year = {f: _stat_value(f, values.get(col, "")) for f, col in _STAT_COLUMNS.items()}
        ly_cols = {f: _LY_SPECIAL.get(f, col + _LY) for f, col in _STAT_COLUMNS.items()}
        last_year = {f: _stat_value(f, values.get(col, "")) for f, col in ly_cols.items()}

        ly = None
        if any(v is not None for v in last_year.values()):
            ly = HotelStats(start=_year_earlier(start), end=_year_earlier(end), **last_year)
        return [HotelStats(start=start, end=end, last_year=ly, source_file=path.name, **this_year)]

    def parse(self, path: Path) -> list[Reservation]:
        return []  # statistics, not reservations
