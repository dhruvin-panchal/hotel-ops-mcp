"""Loads every report in the reports folder and answers questions about it."""

from __future__ import annotations

import os
import shutil
import tomllib
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from pathlib import Path

from .models import HotelStats, Property, Reservation, Status
from .parsers import PARSERS, SUPPORTED_SUFFIXES, parse_any

CONFIG_NAME = "hotel-ops.toml"
INBOX_PATTERN = "hotel-ops-*"
# Reports that are a complete snapshot (e.g. "everyone in house now"): only the newest file of
# each kind is used, so guests who left or bookings that were cancelled drop off on their own.
SNAPSHOT_PARSERS = {p.name for p in PARSERS if getattr(p, "snapshot", False)}


@dataclass
class FileReport:
    name: str
    parser: str | None
    reservations: int
    error: str | None = None
    stats_periods: int = 0
    superseded: bool = False


@dataclass
class Store:
    folder: Path
    property: Property = field(default_factory=Property)
    reservations: list[Reservation] = field(default_factory=list)
    files: list[FileReport] = field(default_factory=list)
    stats: list[HotelStats] = field(default_factory=list)
    inbox: Path | None = None
    imported: list[str] = field(default_factory=list)
    _signature: tuple = field(default=(), repr=False)

    # ---- loading -------------------------------------------------------

    @classmethod
    def load(cls, folder: str | os.PathLike, inbox: str | os.PathLike | None = None) -> "Store":
        store = cls(folder=Path(folder).expanduser(), inbox=Path(inbox).expanduser() if inbox else None)
        store.reload()
        return store

    def _inbox(self) -> Path | None:
        if self.inbox:
            return self.inbox
        configured = self.property.facts.get("import", {})
        if isinstance(configured, dict) and configured.get("from"):
            return Path(str(configured["from"])).expanduser()
        return None

    def import_inbox(self) -> list[str]:
        """Move fresh exports named hotel-ops-*.csv/.xlsx from the inbox (e.g. Downloads) into the
        reports folder, replacing any older file with the same name."""
        inbox = self._inbox()
        moved: list[str] = []
        if not inbox or not inbox.is_dir() or inbox.resolve() == self.folder.resolve():
            return moved
        for path in sorted(inbox.glob(INBOX_PATTERN)):
            if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
                target = self.folder / path.name
                try:
                    if target.exists():
                        target.unlink()
                    shutil.move(str(path), str(target))
                    moved.append(path.name)
                except OSError:
                    continue  # still being written, or locked; next call picks it up
        return moved

    def signature(self) -> tuple:
        def files(folder: Path | None, pattern: str = "*") -> list:
            if not folder or not folder.is_dir():
                return []
            out = []
            for p in folder.glob(pattern):
                if p.is_file() and (p.suffix.lower() in SUPPORTED_SUFFIXES or p.name == CONFIG_NAME):
                    st = p.stat()
                    out.append((str(p), st.st_mtime_ns, st.st_size))
            return sorted(out)
        return tuple(files(self.folder)) + tuple(files(self._inbox(), INBOX_PATTERN))

    def refresh_if_changed(self) -> bool:
        """Reload when files in the reports folder or new exports in the inbox have changed."""
        if self.signature() != self._signature:
            self.reload()
            return True
        return False

    def reload(self) -> None:
        if not self.folder.is_dir():
            raise FileNotFoundError(f"Reports folder not found: {self.folder}")
        self.property = load_property(self.folder / CONFIG_NAME)
        self.imported = self.import_inbox()

        by_confirmation: dict[str, Reservation] = {}
        by_period: dict[tuple, HotelStats] = {}
        self.files = []
        # Oldest first, so a newer export of the same reservation wins.
        paths = sorted(
            (p for p in self.folder.iterdir() if p.suffix.lower() in SUPPORTED_SUFFIXES and p.is_file()),
            key=lambda p: (p.stat().st_mtime, p.name),
        )
        parsed = []
        for path in paths:
            try:
                parsed.append((path, parse_any(path)))
            except Exception as exc:  # one bad file should not stop the rest
                self.files.append(FileReport(path.name, None, 0, error=str(exc)))
        newest = {result.parser: path for path, result in parsed if result.parser in SNAPSHOT_PARSERS}
        for path, result in parsed:
            superseded = result.parser in SNAPSHOT_PARSERS and newest[result.parser] != path
            self.files.append(FileReport(path.name, result.parser, len(result.reservations),
                                         stats_periods=len(result.stats), superseded=superseded))
            if superseded:
                continue
            for res in result.reservations:
                by_confirmation[res.confirmation] = _merge(by_confirmation.get(res.confirmation), res)
            for st in result.stats:
                by_period[(st.start, st.end)] = st
        self.reservations = sorted(by_confirmation.values(), key=lambda r: (r.arrival, r.guest_name))
        self.stats = sorted(by_period.values(), key=lambda st: (st.start, st.end))
        self._signature = self.signature()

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
