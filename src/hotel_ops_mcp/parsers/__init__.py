"""Parser registry. Dedicated PMS parsers go first; the generic parser is the fallback."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..models import HotelStats, Reservation
from .base import Parser, read_rows
from .choice_advantage import (
    ChoiceAdvantageFutureReservations,
    ChoiceAdvantageHotelStatistics,
    ChoiceAdvantageInHouse,
)
from .generic import GenericParser

# Add new PMS-specific parsers ABOVE GenericParser so they get first pick.
PARSERS: list[Parser] = [
    ChoiceAdvantageHotelStatistics(),
    ChoiceAdvantageInHouse(),
    ChoiceAdvantageFutureReservations(),
    GenericParser(),
]

SUPPORTED_SUFFIXES = {".csv", ".xlsx", ".xlsm"}


@dataclass
class ParseResult:
    parser: str | None
    reservations: list[Reservation] = field(default_factory=list)
    stats: list[HotelStats] = field(default_factory=list)


def pick_parser(path: Path) -> Parser | None:
    headers, _ = read_rows(path)
    for parser in PARSERS:
        if parser.can_parse(path, headers):
            return parser
    return None


def parse_any(path: Path) -> ParseResult:
    parser = pick_parser(path)
    if parser is None:
        return ParseResult(None)
    stats = parser.parse_stats(path) if hasattr(parser, "parse_stats") else []
    return ParseResult(parser.name, parser.parse(path), stats)


def parse_file(path: Path) -> tuple[str | None, list[Reservation]]:
    """Return (parser name, reservations). Parser name is None if nothing matched."""
    result = parse_any(path)
    return result.parser, result.reservations


__all__ = ["PARSERS", "SUPPORTED_SUFFIXES", "ParseResult", "Parser", "parse_any", "parse_file", "pick_parser"]
