"""Turns store results into short, readable text for the AI assistant.

Guest privacy: everything a tool returns is sent to the AI assistant you
connect. By default guest names are reduced to initials. Set the environment
variable HOTEL_OPS_GUEST_NAMES to "full" to show full names or "hidden" to
remove them entirely.
"""

from __future__ import annotations

import os
from collections import Counter
from datetime import date, datetime, timedelta

from .models import HotelStats, Reservation
from .store import Performance, Store

NAME_MODES = ("initials", "full", "hidden")


def name_mode() -> str:
    mode = os.environ.get("HOTEL_OPS_GUEST_NAMES", "initials").strip().lower()
    return mode if mode in NAME_MODES else "initials"


def display_name(name: str, mode: str | None = None) -> str:
    mode = mode or name_mode()
    if mode == "full":
        return name
    if mode == "hidden":
        return "(guest)"
    # "Lopez, Maria" -> "Maria Lopez"
    if "," in name:
        last, _, first = name.partition(",")
        name = f"{first.strip()} {last.strip()}"
    parts = [p for p in name.replace(".", " ").split() if p]
    return " ".join(f"{p[0].upper()}." for p in parts) or "(guest)"


def money(value: float | None) -> str:
    return "n/a" if value is None else f"${value:,.2f}"


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def parse_day(text: str | None) -> date:
    """Accept 'today', 'tomorrow', 'yesterday', YYYY-MM-DD or MM/DD/YYYY."""
    today = date.today()
    t = (text or "today").strip().lower()
    if t in ("", "today", "tonight"):
        return today
    if t == "tomorrow":
        return today + timedelta(days=1)
    if t in ("yesterday", "last night"):
        return today - timedelta(days=1)
    if t.count("/") == 1:  # "12/24" means this year
        t = f"{t}/{today.year}"
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Couldn't read the date {text!r}. Use YYYY-MM-DD, MM/DD/YYYY, 'today' or 'tomorrow'.")


def reservation_line(r: Reservation) -> str:
    bits = [display_name(r.guest_name)]
    if r.room_number:
        bits.append(f"room {r.room_number}")
    if r.room_type:
        bits.append(r.room_type)
    bits.append(f"{r.arrival:%m/%d}–{r.departure:%m/%d} ({r.nights} nt)")
    if r.eta:
        bits.append(f"ETA {r.eta:%I:%M %p}".replace(" 0", " "))
    if r.rate is not None:
        bits.append(f"{money(r.rate)}/nt")
    if r.source:
        bits.append(r.source)
    bits.append(r.status.value.replace("_", " "))
    bits.append(f"conf {r.confirmation}")
    return "- " + " · ".join(bits)


def reservation_list(title: str, items: list[Reservation]) -> str:
    if not items:
        return f"{title}: none."
    return f"{title} ({len(items)}):\n" + "\n".join(reservation_line(r) for r in items)


def performance_block(perf: Performance, label: str) -> str:
    lines = [
        f"{label}:",
        f"- Rooms sold: {perf.rooms_sold}"
        + (f" of {perf.rooms_available} available" if perf.rooms_available else ""),
        f"- Occupancy: {pct(perf.occupancy)}",
        f"- ADR: {money(perf.adr)}",
        f"- RevPAR: {money(perf.revpar)}",
        f"- Room revenue: {money(perf.room_revenue)}",
    ]
    missing = sum(n.missing_rates for n in perf.nights)
    if missing:
        lines.append(f"- Note: {missing} room night(s) had no rate in the reports and count as $0.")
    if perf.rooms_available is None:
        lines.append("- Note: set total_rooms in hotel-ops.toml to get occupancy and RevPAR.")
    return "\n".join(lines)


def manager_report(store: Store, day: date) -> str:
    """Daily manager's report for the night of ``day``."""
    prop = store.property
    tonight = store.performance(day, day)
    mtd = store.performance(day.replace(day=1), day)
    arrivals = store.arrivals(day)
    departures = store.departures(day)
    in_house = store.in_house(day)
    stayovers = [r for r in in_house if r.arrival < day]
    mix = Counter((r.source or "Unknown") for r in in_house)

    forecast_lines = []
    for i in range(1, 8):
        night = day + timedelta(days=i)
        n = store.performance(night, night)
        forecast_lines.append(f"- {night:%a %m/%d}: {n.rooms_sold} rooms, {pct(n.occupancy)} occ, ADR {money(n.adr)}")

    sections = [
        f"# Manager's report — {prop.name} — {day:%A, %B %d, %Y}",
        performance_block(tonight, "Tonight"),
        performance_block(mtd, f"Month to date ({day:%B} 1–{day.day})"),
        f"Movement: {len(arrivals)} arrivals, {len(departures)} departures, {len(stayovers)} stayovers.",
        "Business mix tonight:\n" + ("\n".join(f"- {k}: {v}" for k, v in mix.most_common()) or "- none"),
        "Next 7 nights (on the books):\n" + "\n".join(forecast_lines),
        reservation_list("Arrivals", arrivals),
        reservation_list("Departures", departures),
    ]
    return "\n\n".join(sections)


def property_facts(store: Store) -> str:
    prop = store.property
    lines = [f"Property: {prop.name}"]
    if prop.total_rooms:
        lines.append(f"Total rooms: {prop.total_rooms}")
    if prop.check_in_time:
        lines.append(f"Check-in: {prop.check_in_time}")
    if prop.check_out_time:
        lines.append(f"Check-out: {prop.check_out_time}")
    for key, value in prop.facts.items():
        if key == "import":
            continue
        label = key.replace("_", " ").capitalize()
        if isinstance(value, dict):
            lines.append(f"{label}:")
            lines.extend(f"  - {k.replace('_', ' ')}: {_fmt(v)}" for k, v in value.items())
        else:
            lines.append(f"{label}: {_fmt(value)}")
    if len(lines) == 1:
        lines.append("No facts yet. Add them to hotel-ops.toml in the reports folder.")
    return "\n".join(lines)


def _fmt(value: object) -> str:
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value)


def _change(now: float | None, before: float | None, kind: str) -> str:
    if now is None or before is None:
        return ""
    if kind == "pct":
        return f" ({(now - before) * 100:+.1f} pts vs last year)"
    if before == 0:
        return ""
    return f" ({(now - before) / before * 100:+.1f}% vs last year)"


def hotel_stats_block(st: HotelStats) -> str:
    ly = st.last_year
    g = (lambda name: getattr(ly, name) if ly else None)
    lines = [f"Official statistics {st.start:%m/%d/%Y}–{st.end:%m/%d/%Y} (from {st.source_file}):"]
    rows = [
        ("Occupancy (of rooms available to sell)", pct(st.occupancy), _change(st.occupancy, g("occupancy"), "pct")),
        ("ADR", money(st.adr), _change(st.adr, g("adr"), "num")),
        ("RevPAR", money(st.revpar), _change(st.revpar, g("revpar"), "num")),
        ("Room revenue", money(st.room_revenue), _change(st.room_revenue, g("room_revenue"), "num")),
        ("Total revenue", money(st.total_revenue), _change(st.total_revenue, g("total_revenue"), "num")),
        ("Rooms occupied", _num(st.rooms_occupied), _change(st.rooms_occupied, g("rooms_occupied"), "num")),
        ("Rooms available to sell", _num(st.rooms_available), ""),
        ("Out-of-order room nights", _num(st.out_of_order), ""),
        ("Arrivals / walk-ins / no-shows", f"{_num(st.arrivals)} / {_num(st.walk_ins)} / {_num(st.no_shows)}", ""),
        ("Cancellations for arrival day", _num(st.cancellations), ""),
    ]
    lines += [f"- {label}: {value}{change}" for label, value, change in rows]
    if ly:
        lines.append(f"Last year ({ly.start:%m/%d/%Y}–{ly.end:%m/%d/%Y}): occupancy {pct(ly.occupancy)}, "
                     f"ADR {money(ly.adr)}, RevPAR {money(ly.revpar)}, room revenue {money(ly.room_revenue)}")
    return "\n".join(lines)


def _num(value: int | None) -> str:
    return "n/a" if value is None else f"{value:,}"
