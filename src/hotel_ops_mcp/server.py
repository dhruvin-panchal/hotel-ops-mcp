"""The MCP server: the tools an AI assistant can call.

Run it with:  hotel-ops-mcp --reports /path/to/your/reports
or set HOTEL_OPS_REPORTS_DIR and run:  hotel-ops-mcp
"""

from __future__ import annotations

import argparse
import os
import sys

from mcp.server.mcpserver import MCPServer

from . import __version__
from . import formatting as fmt
from .store import CONFIG_NAME, Store

INSTRUCTIONS = """\
Tools for hotel operations, read from PMS report exports in a local folder.
Dates accept 'today', 'tomorrow', 'yesterday', YYYY-MM-DD or MM/DD/YYYY.
Guest names may be shown as initials for privacy; never guess full names.
Data is only as current as the latest export: say so when it matters, and
call reload_reports after the user exports new files.
"""

server = MCPServer(name="hotel-ops", version=__version__, instructions=INSTRUCTIONS)
_store: Store | None = None


def store() -> Store:
    global _store
    if _store is None:
        folder = os.environ.get("HOTEL_OPS_REPORTS_DIR")
        if not folder:
            raise RuntimeError(
                "No reports folder set. Start the server with --reports <folder> "
                "or set HOTEL_OPS_REPORTS_DIR."
            )
        _store = Store.load(folder, inbox=os.environ.get("HOTEL_OPS_INBOX") or None)
    else:
        _store.refresh_if_changed()
    return _store


def _coverage() -> str:
    s = store()
    parts = []
    if s.reservations:
        first = min(r.arrival for r in s.reservations)
        last = max(r.departure for r in s.reservations)
        parts.append(f"{len(s.reservations)} reservations covering {first:%m/%d/%Y} to {last:%m/%d/%Y}.")
    else:
        parts.append("No reservations loaded.")
    if s.stats:
        parts.append(f"{len(s.stats)} official statistics period(s), latest {s.stats[-1].start:%m/%d/%Y}"
                     f"–{s.stats[-1].end:%m/%d/%Y}.")
    return " ".join(parts)


@server.tool()
def report_status() -> str:
    """Show which report files are loaded, which parser read each one, and the dates they cover."""
    s = store()
    lines = [f"Reports folder: {s.folder}", f"Property: {s.property.name}", _coverage(), "Files:"]
    for f in s.files:
        if f.error:
            lines.append(f"- {f.name}: could not read ({f.error})")
        elif f.superseded:
            lines.append(f"- {f.name}: older copy of '{f.parser}', ignored (a newer export is loaded)")
        elif f.parser is None:
            lines.append(f"- {f.name}: format not recognised (no parser matched its columns)")
        elif f.stats_periods:
            lines.append(f"- {f.name}: official statistics via '{f.parser}' parser")
        else:
            lines.append(f"- {f.name}: {f.reservations} reservations via '{f.parser}' parser")
    if not s.files:
        lines.append("- none (export CSV or Excel reports from your PMS into the folder)")
    if s.imported:
        lines.append("Just imported from the inbox: " + ", ".join(s.imported))
    inbox = s._inbox()
    lines.append(f"Inbox for new exports: {inbox}" if inbox else "Inbox: not set")
    lines.append(f"Guest names shown as: {fmt.name_mode()}")
    return "\n".join(lines)


@server.tool()
def reload_reports() -> str:
    """Re-read the reports folder now. The tools also reload on their own when files change."""
    store().reload()
    return "Reloaded. " + _coverage()


@server.tool()
def arrivals(day: str = "today") -> str:
    """List guests arriving on a day, with room, room type, ETA, rate and source."""
    d = fmt.parse_day(day)
    return fmt.reservation_list(f"Arrivals for {d:%a %m/%d/%Y}", store().arrivals(d))


@server.tool()
def departures(day: str = "today") -> str:
    """List guests departing (checking out) on a day."""
    d = fmt.parse_day(day)
    return fmt.reservation_list(f"Departures for {d:%a %m/%d/%Y}", store().departures(d))


@server.tool()
def in_house(night: str = "today") -> str:
    """List guests staying in the hotel on the night of a given date."""
    d = fmt.parse_day(night)
    return fmt.reservation_list(f"In-house on the night of {d:%a %m/%d/%Y}", store().in_house(d))


@server.tool()
def late_arrivals(day: str = "today", after: str = "22:00") -> str:
    """List not-yet-arrived guests whose ETA is at or after a time (24h 'HH:MM' or '10 PM')."""
    from .parsers.base import parse_time

    d = fmt.parse_day(day)
    t = parse_time(after)
    if t is None:
        raise ValueError(f"Couldn't read the time {after!r}. Try '22:00' or '10 PM'.")
    return fmt.reservation_list(f"Arrivals on {d:%m/%d} with ETA at or after {t:%H:%M}",
                                store().late_arrivals(d, t))


@server.tool()
def find_reservation(query: str) -> str:
    """Find reservations by guest name, confirmation number or room number (newest stays first)."""
    matches = sorted(store().search(query), key=lambda r: r.arrival, reverse=True)
    text = fmt.reservation_list(f"Matches for {query!r}", matches[:25])
    if len(matches) > 25:
        text += f"\n(Showing the 25 most recent of {len(matches)} matches. Narrow the search to see others.)"
    return text


@server.tool()
def performance(start: str, end: str = "") -> str:
    """Occupancy, ADR, RevPAR and room revenue for the nights from start to end (inclusive).

    Leave end empty for a single night.
    """
    s = fmt.parse_day(start)
    e = fmt.parse_day(end) if end else s
    perf = store().performance(s, e)
    label = f"Nights {min(s, e):%m/%d/%Y}–{max(s, e):%m/%d/%Y}" if s != e else f"Night of {s:%m/%d/%Y}"
    lines = [fmt.performance_block(perf, label)]
    if len(perf.nights) > 1:
        lines.append("By night:")
        lines.extend(
            f"- {n.night:%a %m/%d}: {n.rooms_sold} sold, {fmt.pct(n.occupancy)}, ADR {fmt.money(n.adr)}, "
            f"RevPAR {fmt.money(n.revpar)}"
            for n in perf.nights
        )
    return "\n".join(lines)


@server.tool()
def hotel_statistics(start: str = "", end: str = "") -> str:
    """Official occupancy, ADR, RevPAR and revenue as reported by the PMS (e.g. the Hotel Statistics
    report), compared with last year when available. With no dates, shows every period loaded;
    with dates, shows the periods that overlap them. Prefer these over figures calculated from
    reservation lists when both exist."""
    s = store()
    periods = s.stats
    if start:
        a = fmt.parse_day(start)
        b = fmt.parse_day(end) if end else a
        a, b = min(a, b), max(a, b)
        periods = [p for p in periods if p.start <= b and p.end >= a]
    if not periods:
        return ("No official statistics loaded for those dates. Export the PMS statistics report "
                "(for choiceADVANTAGE: Hotel Statistics with 'Generate report as .CSV file') into the reports folder.")
    return "\n\n".join(fmt.hotel_stats_block(p) for p in periods)


@server.tool()
def manager_report(day: str = "today") -> str:
    """Daily manager's report: tonight's and month-to-date KPIs, movement, business mix,
    7-night outlook, arrivals and departures. Use it to draft the daily email to ownership."""
    return fmt.manager_report(store(), fmt.parse_day(day))


@server.tool()
def property_facts() -> str:
    """Facts about the hotel (rooms, amenities, policies, distances, rates) from hotel-ops.toml.
    Use these when drafting RFP responses, group quotes or guest replies."""
    return fmt.property_facts(store())


@server.prompt()
def draft_rfp_response(request: str) -> str:
    """Draft a reply to a corporate or group RFP using the hotel's facts and recent performance."""
    return (
        "You are helping a hotel's sales team reply to this RFP or group request:\n\n"
        f"{request}\n\n"
        "First call property_facts, and call performance for the requested dates if dates are given, "
        "to judge demand. Then draft a concise, professional reply that answers every question asked, "
        "uses only facts from property_facts (flag anything missing as [CONFIRM]), and proposes a rate "
        "with a short rationale. End with a list of items the sales manager must confirm before sending."
    )


@server.prompt()
def daily_manager_email(day: str = "today") -> str:
    """Write the daily manager's email to ownership from the manager's report."""
    return (
        f"Call manager_report for {day!r}. Write a short email to ownership: three headline numbers "
        "(occupancy, ADR, RevPAR) for last night and month to date, notable arrivals or groups, the "
        "7-night outlook, and anything needing attention. Plain language, no more than 200 words."
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="hotel-ops-mcp", description=__doc__.splitlines()[0])
    parser.add_argument("--reports", help="Folder of exported PMS reports (or set HOTEL_OPS_REPORTS_DIR)")
    parser.add_argument("--inbox", help="Folder to pick up new hotel-ops-*.csv exports from, e.g. Downloads "
                        "(or set [import] from = ... in hotel-ops.toml)")
    parser.add_argument("--guest-names", choices=fmt.NAME_MODES,
                        help="How to show guest names to the assistant (default: initials)")
    parser.add_argument("--check", action="store_true",
                        help="Load the folder, print what was found, and exit (no server)")
    parser.add_argument("--version", action="version", version=f"hotel-ops-mcp {__version__}")
    args = parser.parse_args(argv)

    if args.reports:
        os.environ["HOTEL_OPS_REPORTS_DIR"] = args.reports
    if args.inbox:
        os.environ["HOTEL_OPS_INBOX"] = args.inbox
    if args.guest_names:
        os.environ["HOTEL_OPS_GUEST_NAMES"] = args.guest_names

    if args.check:
        try:
            print(report_status())
        except Exception as exc:
            print(f"Problem: {exc}", file=sys.stderr)
            sys.exit(1)
        if not store().property.total_rooms:
            print(f"\nTip: add total_rooms to {CONFIG_NAME} for occupancy and RevPAR.")
        return

    server.run("stdio")


if __name__ == "__main__":  # pragma: no cover
    main()
