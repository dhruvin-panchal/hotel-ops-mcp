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
