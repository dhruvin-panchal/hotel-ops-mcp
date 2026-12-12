"""Generate a fully synthetic reservation export for demos and tests.

Every name, confirmation number and booking is made up. Real guest data must
never be committed to this repository.

    python scripts/make_sample_data.py --start 2026-12-01 --days 62 --out examples/sample-hotel
"""

from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

FIRST = ["Avery", "Jordan", "Riley", "Casey", "Morgan", "Taylor", "Quinn", "Rowan", "Skyler", "Emerson",
         "Harper", "Reese", "Sawyer", "Parker", "Logan", "Kendall", "Drew", "Elliot", "Hayden", "Jamie"]
LAST = ["Alder", "Birch", "Cedar", "Dalton", "Ellery", "Fairfax", "Garrow", "Hollis", "Ingram", "Juniper",
        "Kessler", "Larkin", "Merritt", "Norwood", "Oakley", "Prescott", "Quimby", "Redfern", "Sterling", "Thorne"]
ROOM_TYPES = [("King", 0.45, 1.0), ("Queen Queen", 0.35, 1.08), ("King Suite", 0.15, 1.35), ("ADA King", 0.05, 1.0)]
SOURCES = [("Brand.com", 0.30), ("OTA - Expedia", 0.22), ("OTA - Booking.com", 0.16), ("Corporate", 0.12),
           ("Walk-in", 0.06), ("Group", 0.08), ("AAA/Senior", 0.06)]
TOTAL_ROOMS = 80


def pick(rng: random.Random, weighted):
    r, acc = rng.random(), 0.0
    for item in weighted:
        acc += item[1]
        if r <= acc:
            return item
    return weighted[-1]


def generate(start: date, days: int, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    rows, occupied = [], {}
    for offset in range(days):
        night = start + timedelta(days=offset)
        weekend = night.weekday() in (4, 5)
        base_rate = 159 if weekend else 129
        target = int(TOTAL_ROOMS * (0.82 if weekend else 0.66) + rng.randint(-6, 6))
        new = max(0, target - occupied.get(night, 0))
        for _ in range(new):
            stay = rng.choice([1, 1, 1, 2, 2, 3, 4])
            room_type, _, mult = pick(rng, ROOM_TYPES)
            source = pick(rng, SOURCES)[0]
            rate = round(base_rate * mult * rng.uniform(0.9, 1.15), 2)
            if source == "Group":
                rate = round(rate * 0.85, 2)
            depart = night + timedelta(days=stay)
            for k in range(stay):
                occupied[night + timedelta(days=k)] = occupied.get(night + timedelta(days=k), 0) + 1
            eta_h = rng.choice([14, 15, 15, 16, 17, 18, 19, 20, 21, 22, 23])
            rows.append({
                "arrival": night, "departure": depart, "room_type": room_type, "source": source,
                "rate": rate, "eta": f"{eta_h % 12 or 12}:{rng.choice(['00', '30'])} {'PM' if eta_h >= 12 else 'AM'}",
                "guest": f"{rng.choice(LAST)}, {rng.choice(FIRST)}", "adults": rng.choice([1, 1, 2, 2, 3]),
                "eta_hour": eta_h,
            })
    rng.shuffle(rows)
    for i, row in enumerate(rows):
        row["conf"] = f"EX{100000 + i}"
        cancelled = rng.random() < 0.04
        row["status"] = "Cancelled" if cancelled else "Reserved"
    return sorted(rows, key=lambda r: (r["arrival"], r["guest"]))


def write(rows: list[dict], out: Path, as_of: date) -> None:
    out.mkdir(parents=True, exist_ok=True)
    rooms = iter(range(10**6))
    with (out / "reservations.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Example Inn & Suites"])
        w.writerow(["Reservation List — synthetic demo data"])
        w.writerow([])
        w.writerow(["Conf #", "Guest Name", "Arrival", "Departure", "Status", "Room", "Room Type",
                    "Rate", "ETA", "Source", "Adults"])
        for r in rows:
            status = r["status"]
            room = ""
            # The export is taken at 5 PM on as_of: guests due later haven't arrived yet.
            due_later = r["arrival"] == as_of and r["eta_hour"] >= 17
            if status != "Cancelled" and r["arrival"] <= as_of < r["departure"] and not due_later:
                status, room = "In House", str(101 + next(rooms) % TOTAL_ROOMS)
            elif status != "Cancelled" and r["departure"] <= as_of:
                status = "Checked Out"
            w.writerow([r["conf"], r["guest"], f"{r['arrival']:%m/%d/%Y}", f"{r['departure']:%m/%d/%Y}",
                        status, room, r["room_type"], f"${r['rate']:,.2f}", r["eta"], r["source"], r["adults"]])
        w.writerow([])
        w.writerow(["", "Total reservations", len(rows)])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-12-01")
    ap.add_argument("--days", type=int, default=62)
    ap.add_argument("--as-of", default="2026-12-15", help="Date the export was taken")
    ap.add_argument("--out", default="examples/sample-hotel")
    a = ap.parse_args()
    write(generate(date.fromisoformat(a.start), a.days), Path(a.out), date.fromisoformat(a.as_of))
    print(f"Wrote {a.out}/reservations.csv")
