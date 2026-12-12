"""Parser registry. Dedicated PMS parsers go first; the generic parser is the fallback."""

from __future__ import annotations

from pathlib import Path

from ..models import Reservation
from .base import Parser, read_rows
from .generic import GenericParser

# Add new PMS-specific parsers ABOVE GenericParser so they get first pick.
PARSERS: list[Parser] = [
    GenericParser(),
]

SUPPORTED_SUFFIXES = {".csv", ".xlsx", ".xlsm"}


def pick_parser(path: Path) -> Parser | None:
    headers, _ = read_rows(path)
    for parser in PARSERS:
        if parser.can_parse(path, headers):
            return parser
    return None


def parse_file(path: Path) -> tuple[str | None, list[Reservation]]:
    """Return (parser name, reservations). Parser name is None if nothing matched."""
    parser = pick_parser(path)
    if parser is None:
        return None, []
    return parser.name, parser.parse(path)


__all__ = ["PARSERS", "SUPPORTED_SUFFIXES", "Parser", "parse_file", "pick_parser"]
