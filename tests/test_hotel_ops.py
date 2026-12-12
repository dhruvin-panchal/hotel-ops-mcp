from __future__ import annotations

import asyncio
import csv
from datetime import date, time
from pathlib import Path

import pytest

from hotel_ops_mcp import formatting as fmt
from hotel_ops_mcp.models import Status
from hotel_ops_mcp.parsers import parse_file
from hotel_ops_mcp.parsers.base import parse_date, parse_money, parse_status, parse_time
from hotel_ops_mcp.store import Store

SAMPLE = Path(__file__).parent.parent / "examples" / "sample-hotel"


def write_csv(path: Path, header: list[str], rows: list[list[str]], preamble: int = 0) -> Path:
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        for i in range(preamble):
            w.writerow([f"Report title line {i}"])
        w.writerow(header)
        w.writerows(rows)
    return path


@pytest.fixture
def tiny(tmp_path: Path) -> Store:
    write_csv(
        tmp_path / "res.csv",
        ["Confirmation Number", "Last Name", "First Name", "Check In", "Check Out", "Status", "Rate", "ETA",
         "Market Segment"],
        [
            ["A1", "Alder", "Avery", "12/10/2026", "12/12/2026", "In House", "$100.00", "3:00 PM", "Brand.com"],
            ["A2", "Birch", "Blake", "12/11/2026", "12/12/2026", "Reserved", "200", "11:30 PM", "OTA"],
            ["A3", "Cedar", "Casey", "12/11/2026", "12/13/2026", "Cancelled", "150", "", "OTA"],
            ["A4", "Dalton", "Dana", "12/11/2026", "12/12/2026", "No Show", "90", "", "OTA"],
            ["", "", "Totals", "", "", "", "$540.00", "", ""],
        ],
        preamble=2,
    )
    (tmp_path / "hotel-ops.toml").write_text('[property]\nname = "Tiny Inn"\ntotal_rooms = 10\n')
    return Store.load(tmp_path)


def test_value_parsers():
    assert parse_date("12/05/2026") == date(2026, 12, 5)
    assert parse_date("2026-12-05") == date(2026, 12, 5)
    assert parse_date("12/05/26") == date(2026, 12, 5)
    assert parse_date("Totals") is None
    assert parse_time("11:30 PM") == time(23, 30)
    assert parse_time("22:15") == time(22, 15)
    assert parse_money("$1,234.50") == 1234.5
    assert parse_money("(25.00)") == -25.0
    assert parse_status("CXL") is Status.CANCELLED
    assert parse_status("No-Show") is Status.NO_SHOW
    assert parse_status("In House") is Status.CHECKED_IN
    assert parse_status("Due In") is Status.RESERVED
    assert parse_status("") is Status.RESERVED


def test_generic_parser_handles_title_block_split_names_and_totals(tiny: Store):
    assert [f.parser for f in tiny.files] == ["generic"]
    assert len(tiny.reservations) == 4  # the totals row is skipped
    avery = next(r for r in tiny.reservations if r.confirmation == "A1")
    assert avery.guest_name == "Avery Alder"
    assert avery.rate == 100.0 and avery.source == "Brand.com"


def test_front_desk_lists(tiny: Store):
    d = date(2026, 12, 11)
    assert {r.confirmation for r in tiny.arrivals(d)} == {"A2", "A4"}  # cancelled excluded
    assert {r.confirmation for r in tiny.in_house(d)} == {"A1", "A2"}  # no-show excluded
    assert {r.confirmation for r in tiny.departures(date(2026, 12, 12))} == {"A1", "A2"}
    assert [r.confirmation for r in tiny.late_arrivals(d, time(22, 0))] == ["A2"]


def test_performance_math(tiny: Store):
    perf = tiny.performance(date(2026, 12, 11), date(2026, 12, 11))
    assert perf.rooms_sold == 2
    assert perf.room_revenue == 300.0
    assert perf.occupancy == pytest.approx(0.2)
    assert perf.adr == pytest.approx(150.0)
    assert perf.revpar == pytest.approx(30.0)


def test_newer_export_wins_for_same_confirmation(tmp_path: Path):
    import os

    old = write_csv(tmp_path / "old.csv", ["Conf", "Guest", "Arrival", "Departure", "Rate"],
                    [["Z9", "Q Person", "2026-12-01", "2026-12-03", "100"]])
    new = write_csv(tmp_path / "new.csv", ["Conf", "Guest", "Arrival", "Departure", "Rate"],
                    [["Z9", "Q Person", "2026-12-01", "2026-12-04", "100"]])
    os.utime(old, (1, 1))
    os.utime(new, (2, 2))
    store = Store.load(tmp_path)
    assert len(store.reservations) == 1
    assert store.reservations[0].departure == date(2026, 12, 4)


def test_unrecognised_file_is_reported_not_fatal(tmp_path: Path):
    write_csv(tmp_path / "weird.csv", ["Alpha", "Beta", "Gamma"], [["1", "2", "3"]])
    store = Store.load(tmp_path)
    assert store.files[0].parser is None
    assert store.reservations == []


def test_name_privacy_modes():
    assert fmt.display_name("Lopez, Maria", "initials") == "M. L."
    assert fmt.display_name("Maria Lopez", "full") == "Maria Lopez"
    assert fmt.display_name("Maria Lopez", "hidden") == "(guest)"


def test_parse_day_keywords():
    assert fmt.parse_day("2026-12-25") == date(2026, 12, 25)
    with pytest.raises(ValueError):
        fmt.parse_day("next blursday")


def test_sample_data_loads_and_server_tools_run(monkeypatch):
    from hotel_ops_mcp import server

    monkeypatch.setenv("HOTEL_OPS_REPORTS_DIR", str(SAMPLE))
    monkeypatch.setattr(server, "_store", None)

    async def call(name, args):
        result = await server.server.call_tool(name, args)
        return result.content[0].text

    status = asyncio.run(call("report_status", {}))
    assert "via 'generic' parser" in status
    report = asyncio.run(call("manager_report", {"day": "2026-12-15"}))
    assert "Example Inn & Suites" in report and "Occupancy" in report
    # Privacy default: no full sample surnames in output
    assert "Thorne" not in report and "Alder" not in report


def test_sample_csv_parses():
    name, reservations = parse_file(SAMPLE / "reservations.csv")
    assert name == "generic"
    assert len(reservations) > 1000


# ---- choiceADVANTAGE ---------------------------------------------------------

CHOICE = Path(__file__).parent / "fixtures" / "choice-advantage"


def test_choice_advantage_files_are_recognised():
    store = Store.load(CHOICE)
    parsers = {f.name: f.parser for f in store.files}
    assert parsers == {
        "hotel-statistics.csv": "choice_advantage_hotel_statistics",
        "in-house-list.csv": "choice_advantage_in_house",
        "future-reservations.csv": "choice_advantage_future_reservations",
    }


def test_choice_in_house_fields():
    from hotel_ops_mcp.parsers.choice_advantage import ChoiceAdvantageInHouse

    res = {r.confirmation: r for r in ChoiceAdvantageInHouse().parse(CHOICE / "in-house-list.csv")}
    avery = res["9000000001"]
    assert avery.guest_name == "Avery Alder"
    assert avery.arrival == date(2026, 3, 5) and avery.departure == date(2026, 3, 7)
    assert avery.room_number == "104" and avery.room_type == "KNE1"
    assert avery.rate == 119.0 and avery.rate_code == "BAR"
    assert avery.source == "DIRECT" and avery.market == "LEIS"
    assert avery.status is Status.CHECKED_IN
    assert res["9000000003"].guest_name == "Casey Cedar"  # "Last,First" without a space
    assert res["9000000003"].rate_code == "SP2EXP"  # package marker * removed


def test_choice_future_reservations_fields():
    from hotel_ops_mcp.parsers.choice_advantage import ChoiceAdvantageFutureReservations

    res = {r.confirmation: r for r in ChoiceAdvantageFutureReservations().parse(CHOICE / "future-reservations.csv")}
    dana = res["9000000010"]
    assert dana.arrival == date(2026, 3, 7) and dana.nights == 2
    assert dana.rate == 129.0 and dana.room_type == "KNDA" and dana.source == "DIRECT"
    assert res["9000000011"].rate is None  # "SRD" = rate varies by night
    assert res["9000000011"].source == "CRS"


def test_in_house_status_survives_future_reservations_export():
    store = Store.load(CHOICE)
    blake = next(r for r in store.reservations if r.confirmation == "9000000002")
    assert blake.status is Status.CHECKED_IN and blake.room_number == "212"


def test_choice_hotel_statistics():
    store = Store.load(CHOICE)
    assert len(store.stats) == 1
    st = store.stats[0]
    assert (st.start, st.end) == (date(2026, 3, 1), date(2026, 3, 7))
    assert st.total_rooms == 700 and st.rooms_available == 686 and st.rooms_occupied == 480
    assert st.occupancy == pytest.approx(0.6997)
    assert st.adr == 118.5 and st.revpar == 82.57
    assert st.room_revenue == 56643.0 and st.total_revenue == 56953.25
    assert st.walk_ins == 12 and st.no_shows == 4
    ly = st.last_year
    assert ly is not None and ly.start == date(2025, 3, 1)
    assert ly.total_rooms == 700 and ly.out_of_order == 21
    assert ly.occupancy == pytest.approx(0.6333) and ly.revpar == 70.93


def test_hotel_statistics_tool(monkeypatch):
    from hotel_ops_mcp import server

    monkeypatch.setenv("HOTEL_OPS_REPORTS_DIR", str(CHOICE))
    monkeypatch.setattr(server, "_store", None)
    text = asyncio.run(server.server.call_tool("hotel_statistics", {"start": "2026-03-03"})).content[0].text
    assert "RevPAR: $82.57" in text and "vs last year" in text
    assert "Occupancy (of rooms available to sell): 70.0% (+6.6 pts vs last year)" in text


# ---- automation: inbox, snapshots, auto-reload -------------------------------

def _copy(src: Path, dst: Path, mtime: float) -> Path:
    import os
    import shutil

    shutil.copy(src, dst)
    os.utime(dst, (mtime, mtime))
    return dst


def test_inbox_exports_are_imported_and_replace_old_copies(tmp_path: Path):
    reports, inbox = tmp_path / "reports", tmp_path / "Downloads"
    reports.mkdir(); inbox.mkdir()
    (reports / "hotel-ops.toml").write_text(f'[property]\nname = "T"\n\n[import]\nfrom = "{inbox.as_posix()}"\n')
    _copy(CHOICE / "in-house-list.csv", reports / "hotel-ops-in-house.csv", 1000)
    _copy(CHOICE / "in-house-list.csv", inbox / "hotel-ops-in-house.csv", 2000)
    (inbox / "unrelated.csv").write_text("a,b,c\n1,2,3\n")
    store = Store.load(reports)
    assert store.imported == ["hotel-ops-in-house.csv"]
    assert not (inbox / "hotel-ops-in-house.csv").exists()
    assert (inbox / "unrelated.csv").exists()  # only hotel-ops-* files are taken
    assert [f.name for f in store.files] == ["hotel-ops-in-house.csv"]


def test_only_newest_snapshot_report_is_used(tmp_path: Path):
    old = _copy(CHOICE / "in-house-list.csv", tmp_path / "report (1).csv", 1000)
    # the newer in-house export no longer has guest 9000000001 (checked out)
    lines = (CHOICE / "in-house-list.csv").read_text().splitlines()
    newer = tmp_path / "hotel-ops-in-house.csv"
    newer.write_text("\n".join(l for l in lines if "9000000001" not in l) + "\n")
    import os
    os.utime(newer, (2000, 2000))
    store = Store.load(tmp_path)
    assert {r.confirmation for r in store.reservations} == {"9000000002", "9000000003"}
    assert next(f for f in store.files if f.name == old.name).superseded


def test_store_reloads_when_files_change(tmp_path: Path):
    import os

    store = Store.load(tmp_path)
    assert store.reservations == []
    assert store.refresh_if_changed() is False
    dst = _copy(CHOICE / "future-reservations.csv", tmp_path / "hotel-ops-future.csv", 3000)
    assert store.refresh_if_changed() is True
    assert len(store.reservations) == 3
    os.utime(dst, (3000, 3000))
    assert store.refresh_if_changed() is False
