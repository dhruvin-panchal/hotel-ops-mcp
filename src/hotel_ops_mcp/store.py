"""Loads every report in the reports folder and answers questions about it."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from pathlib import Path

from .models import HotelStats, Property, Reservation, Status
from .parsers import SUPPORTED_SUFFIXES, parse_any

CONFIG_NAME = "hotel-ops.toml"


@dataclass
class FileReport:
    name: str
    parser: str | None
    reservations: int
    error: str | None = None
    stats_periods: int = 0


@dataclass
class Store:
    folder: Path
    property: Property = field(default_factory=Property)
    reservations: list[Reservation] = field(default_factory=list)
    files: list[FileReport] = field(default_factory=list)
    stats: list[HotelStats] = field(default_factory=list)

    # ---- loading -------------------------------------------------------

    @classmethod
    def load(cls, folder: str | os.PathLike) -> "Store":
        store = cls(folder=Path(folder).expanduser())
        store.reload()
        return store

    def reload(self) -> None:
        if not self.folder.is_dir():
            raise FileNotFoundError(f"Reports folder not found: {self.folder}")
        self.property = load_property(self.folder / CONFIG_NAME)

        by_confirmation: dict[str, Reservation] = {}
        by_period: dict[tuple, HotelStats] = {}
        self.files = []
        # Oldest first, so a newer export of the same reservation wins.
        paths = sorted(
            (p for p in self.folder.iterdir() if p.suffix.lower() in SUPPORTED_SUFFIXES and p.is_file()),
            key=lambda p: (p.stat().st_mtime, p.name),
        )
        for path in paths:
            try:
                result = parse_any(path)
            except Exception as exc:  # one bad file should not stop the rest
                self.files.append(FileReport(path.name, None, 0, error=str(exc)))
                continue
            self.files.append(FileReport(path.name, result.parser, len(result.reservations),
                                         stats_periods=len(result.stats)))
            for res in result.reservations:
                by_confirmation[res.confirmation] = _merge(by_confirmation.get(res.confirmation), res)
            for st in result.stats:
                by_period[(st.start, st.end)] = st
        self.reservations = sorted(by_confirmation.values(), key=lambda r: (r.arrival, r.guest_name))
        self.stats = sorted(by_period.values(), key=lambda st: (st.start, st.end))

    # ---- front-desk lists ---------------------------------------------

    def arrivals(self, day: date) -> list[Reservation]:
        return [r for r in self.reservations if r.arrival == day and r.status != Status.CANCELLED]

    def departures(self, day: date) -> list[Reservation]:
        return [r for r in self.reservations if r.departure == day and r.status.occupies_room]

    def in_house(self, night: date) -> list[Reservation]:
        return [r for r in self.reservations if r.stays_on(night)]

    def late_arrivals(self, day: date, after: time) -> list[Reservation]:
        return [r for r in self.arrivals(day) if r.eta is not None and r.eta >= after
                and r.status == Status.RESERVED]

    def search(self, text: str) -> list[Reservation]:
        needle = text.lower().strip()
        return [r for r in self.reservations
                if needle in r.guest_name.lower() or needle == r.confirmation.lower()
                or (r.room_number or "").lower() == needle]

    # ---- performance ---------------------------------------------------

    def performance(self, start: date, end: date) -> "Performance":
        """Occupancy, ADR and RevPAR for the nights from ``start`` to ``end`` inclusive."""
        if end < start:
            start, end = end, start
        nights = []
        day = start
        while day <= end:
            staying = self.in_house(day)
            revenue = sum(r.rate or 0.0 for r in staying)
            nights.append(NightStats(day, len(staying), revenue, self.property.total_rooms,
                                     missing_rates=sum(1 for r in staying if r.rate is None)))
            day += timedelta(days=1)
        return Performance(nights)


@dataclass
class NightStats:
    night: date
    rooms_sold: int
    room_revenue: float
    rooms_available: int | None
    missing_rates: int = 0

    @property
    def occupancy(self) -> float | None:
        return self.rooms_sold / self.rooms_available if self.rooms_available else None

    @property
    def adr(self) -> float | None:
        return self.room_revenue / self.rooms_sold if self.rooms_sold else None

    @property
    def revpar(self) -> float | None:
        return self.room_revenue / self.rooms_available if self.rooms_available else None


@dataclass
class Performance:
    nights: list[NightStats]

    @property
    def rooms_sold(self) -> int:
        return sum(n.rooms_sold for n in self.nights)

    @property
    def room_revenue(self) -> float:
        return sum(n.room_revenue for n in self.nights)

    @property
    def rooms_available(self) -> int | None:
        if any(n.rooms_available is None for n in self.nights):
            return None
        return sum(n.rooms_available for n in self.nights)  # type: ignore[misc]

    @property
    def occupancy(self) -> float | None:
        avail = self.rooms_available
        return self.rooms_sold / avail if avail else None

    @property
    def adr(self) -> float | None:
        return self.room_revenue / self.rooms_sold if self.rooms_sold else None

    @property
    def revpar(self) -> float | None:
        avail = self.rooms_available
        return self.room_revenue / avail if avail else None


def _merge(old: Reservation | None, new: Reservation) -> Reservation:
    """Newer exports win, except that a plain 'reserved' row (e.g. from a future-reservations
    report) never downgrades a guest already known to be checked in or out."""
    if old is None:
        return new
    if new.status == Status.RESERVED and old.status in (Status.CHECKED_IN, Status.CHECKED_OUT):
        new.status = old.status
        new.room_number = new.room_number or old.room_number
        new.rate = new.rate if new.rate is not None else old.rate
    return new


def load_property(path: Path) -> Property:
    if not path.exists():
        return Property()
    with path.open("rb") as fh:
        data = tomllib.load(fh)
    prop = data.get("property", {})
    known = {"name", "total_rooms", "check_in_time", "check_out_time"}
    return Property(
        name=str(prop.get("name", "My Hotel")),
        total_rooms=int(prop["total_rooms"]) if prop.get("total_rooms") else None,
        check_in_time=prop.get("check_in_time"),
        check_out_time=prop.get("check_out_time"),
        facts={k: v for k, v in prop.items() if k not in known} | {
            k: v for k, v in data.items() if k != "property"
        },
    )
