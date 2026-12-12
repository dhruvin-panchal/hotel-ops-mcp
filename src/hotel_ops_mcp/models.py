"""Plain data types shared by parsers, metrics and the server."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, time
from enum import Enum


class Status(str, Enum):
    RESERVED = "reserved"
    CHECKED_IN = "checked_in"
    CHECKED_OUT = "checked_out"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"

    @property
    def occupies_room(self) -> bool:
        """Whether a reservation in this status counts toward rooms sold."""
        return self not in (Status.CANCELLED, Status.NO_SHOW)


@dataclass
class Reservation:
    """One reservation, normalised from any PMS export.

    ``rate`` is the nightly room rate before tax. Dates follow hotel convention:
    a guest arriving on the 1st and departing on the 3rd stays the nights of the
    1st and 2nd.
    """

    confirmation: str
    guest_name: str
    arrival: date
    departure: date
    status: Status = Status.RESERVED
    room_number: str | None = None
    room_type: str | None = None
    rate: float | None = None
    eta: time | None = None
    source: str | None = None
    market: str | None = None
    rate_code: str | None = None
    adults: int | None = None
    notes: str | None = None
    source_file: str | None = field(default=None, compare=False)

    @property
    def nights(self) -> int:
        return max((self.departure - self.arrival).days, 0)

    def stays_on(self, night: date) -> bool:
        """True if the guest occupies a room on the night of ``night``."""
        return self.status.occupies_room and self.arrival <= night < self.departure


@dataclass
class Property:
    """Facts about the hotel, read from ``hotel-ops.toml`` in the reports folder."""

    name: str = "My Hotel"
    total_rooms: int | None = None
    check_in_time: str | None = None
    check_out_time: str | None = None
    facts: dict[str, object] = field(default_factory=dict)


@dataclass
class HotelStats:
    """Official period statistics as reported by the PMS (e.g. a night audit
    "Hotel Statistics" report). ``last_year`` holds the same figures for the
    matching period a year earlier, when the report includes them."""

    start: date
    end: date
    total_rooms: int | None = None
    out_of_order: int | None = None
    rooms_available: int | None = None
    rooms_occupied: int | None = None
    comp_rooms: int | None = None
    occupancy: float | None = None  # 0-1, of rooms available to sell
    adr: float | None = None
    revpar: float | None = None
    room_revenue: float | None = None
    other_revenue: float | None = None
    total_revenue: float | None = None
    arrivals: int | None = None
    walk_ins: int | None = None
    no_shows: int | None = None
    cancellations: int | None = None
    departures: int | None = None
    adults: int | None = None
    children: int | None = None
    last_year: "HotelStats | None" = None
    source_file: str | None = field(default=None, compare=False)
