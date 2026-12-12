"""Write synthetic choiceADVANTAGE CSV exports (made-up data, real column layout) for tests."""

import csv
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "choice-advantage"


def q(rows):
    return "\r\n".join(",".join(f'"{c}"' for c in r) for r in rows) + "\r\n"


def hotel_statistics():
    d = "3/1/2026"
    cols = [
        ("Date Range: 3/1/2026 - 3/7/2026", ""),
        ("Room Statistics_Total Rooms", "700"), ("Room Statistics_Out Of Order", "14"),
        ("Room Statistics_Last Year Range_Total Rooms", "700"), ("Room Statistics_Last Year Range_Out Of Order", "21"),
        ("Rooms Available to Sell", "686"), ("Day Use Rooms", "0"), ("Stay Over Rooms", "480"),
        ("Rooms Available to Sell_Last Year Range", "679"), ("Day Use Rooms_Last Year Range", "0"),
        ("Stay Over Rooms_Last Year Range", "430"),
        ("Total Revenue Rooms", "478"), ("Comp Rooms", "2"),
        ("Total Revenue Rooms_Last Year Range", "430"), ("Comp Rooms_Last Year Range", "0"),
        ("Total Non-Revenue Rooms", "2"), ("Total Non-Revenue Rooms_Last Year Range", "0"),
        ("Total Occupied Rooms", "480"), ("Total Occupied Rooms_Last Year Range", "430"),
        ("Occupancy Statistics_Occ% of Total Available Rooms", "69.97%"),
        ("Occupancy Statistics_Occ% of Total Rooms", "68.57%"),
        ("Occupancy Statistics_STR Occ% of Total Rooms", "68.57%"),
        ("Occupancy Statistics_ADR Stay Over Rooms", "118.50"),
        ("Occupancy Statistics_ADR for Total Revenue Rooms", "118.50"),
        ("Occupancy Statistics_STR ADR for Total Revenue Rooms", "118.00"),
        ("Occupancy Statistics_ADR for Total Occupied Rooms", "118.00"),
        (f"Occupancy Statistics_RevPar_{d}", "82.57"), (f"Occupancy Statistics_STR RevPar_{d}", "80.91"),
        ("Occupancy Statistics_Occ% of Total Available Rooms_Last Year Range", "63.33%"),
        ("Occupancy Statistics_Occ% of Total Rooms_Last Year Range", "61.43%"),
        ("Occupancy Statistics_STR Occ% of Total Rooms_Last Year Range", "61.43%"),
        ("Occupancy Statistics_ADR Stay Over Rooms_Last Year Range", "112.00"),
        ("Occupancy Statistics_ADR for Total Revenue Rooms_Last Year Range", "112.00"),
        ("Occupancy Statistics_STR ADR for Total Revenue Rooms_Last Year Range", "112.00"),
        ("Occupancy Statistics_ADR for Total Occupied Rooms_Last Year Range", "112.00"),
        ("Occupancy Statistics_RevPar_Last Year Range", "70.93"),
        ("Occupancy Statistics_STR RevPar_Last Year Range", "68.80"),
        ("Revenue_Room Rev(Non-Exempt From Tax)", "55,643.00"), ("Revenue_Room Rev(Exempt From All Tax)", "1,000.00"),
        ("Revenue_Room Rev(Non-Exempt From Tax)_Last Year Range", "48,160.00"),
        ("Revenue_Room Rev(Exempt From All Tax)_Last Year Range", "0.00"),
        ("Total Room Revenue", "56,643.00"), ("Other Revenue", "310.25"),
        ("Total Room Revenue_Last Year Range", "48,160.00"), ("Other Revenue_Last Year Range", "205.00"),
        ("Total Revenue", "56,953.25"), ("Total Revenue_Last Year Range", "48,365.00"),
        ("Guest Statistics_Number of Adults", "702"), ("Guest Statistics_Number of Children", "41"),
        ("Guest Statistics_Number of Adults_Last Year Range", "640"),
        ("Guest Statistics_Number of Children_Last Year Range", "30"),
        (f"Total Number of Guests_{d}", "743"), ("Total Number of Guests_Last Year Range", "670"),
        ("Average Adults Per Room", "1.46"), ("Average Rate Per Adult", "80.69"), ("Average Revenue Per Adult", "81.13"),
        ("Average Adults Per Room_Last Year Range", "1.49"), ("Average Rate Per Adult_Last Year Range", "75.25"),
        ("Average Revenue Per Adult_Last Year Range", "75.57"),
        ("Today's Activity_Arrived With Reservations", "250"), ("Today's Activity_Walk Ins", "12"),
        ("Today's Activity_No Shows", "4"), ("Today's Activity_Cancellations for Today's Arrivals", "30"),
        ("Today's Activity_Checked Out Today", "255"),
        ("Today's Activity_Arrived With Reservations_Last Year Range", "220"),
        ("Today's Activity_Walk Ins_Last Year Range", "8"), ("Today's Activity_No Shows_Last Year Range", "6"),
        ("Today's Activity_Cancellations for Today's Arrivals_Last Year Range", "25"),
        ("Today's Activity_Checked Out Today_Last Year Range", "228"),
    ]
    assert len(cols) == 69
    (OUT / "hotel-statistics.csv").write_text(q([[c for c, _ in cols], [v for _, v in cols]]) + "\r\n", newline="")


def in_house():
    header = ["Room", "Account", "VIP", "Guest Name", "Company", "Group", "Vehicle ID", "Elite Status",
              "Confirmation Notes", "Arrive", "Depart", "Adults", "Children", "Type", "Rate Code", "Rate", "GTD",
              "Source", "Market", "Balance"]
    rows = [
        ["104", "9000000001", "", "Alder, Avery", "", "", "", "Gold", " Late check-out requested ", "03/05/26",
         "03/07/26", "2", "0", "KNE1", "BAR", "   119.00", "VI", "DIRECT", "LEIS", "(238.00)"],
        ["212", "9000000002", "", "Birch, Blake", "Example Co", "", "", "", "", "03/06/26", "03/08/26", "1", "0",
         "QND1", "LCORP", "    99.00", "DB", "CRS", "CORP", "0.00"],
        ["315", "9000000003", "", "Cedar,Casey", "", "", "", "Platinum", "", "03/06/26", "03/07/26", "2", "1",
         "QND2", "SP2EXP*", "   139.50", "CA", "WI", "LEIS", "(139.50)"],
    ]
    with (OUT / "in-house-list.csv").open("w", newline="") as fh:
        csv.writer(fh, quoting=csv.QUOTE_ALL).writerows([header] + rows)


def future_reservations():
    header = ["Account", "Guest Name", "Frequent Traveler", "Arrival", "Departure", "Nights", "Rate Plan / Package",
              "Room Rate", "Room Type", "Guarantee", "Market", "Guest Tracking", "Source", "IATA # Present",
              "Company", "Booking Date & Time", "User ID", "", ""]
    rows = [
        ["9000000010", "Dalton,Dana", "", "03/07/2026", "03/09/2026", "2", "BAR", "129.00", "KNDA", "CC", "LEIS",
         "LEISURE", "DIRECT", "", "", "2/20/2026 3:15 PM", "CRS", "", ""],
        ["9000000011", "Ellery,Emerson", "", "03/07/2026", "03/14/2026", "7", "LOPQ2*", "SRD", "QND2", "DP", "TOUR",
         "", "", "Y", "", "3/1/2026 10:02 AM", "CRS", "", ""],
        ["9000000002", "Birch,Blake", "", "03/06/2026", "03/08/2026", "2", "LCORP", "99.00", "QND1", "DB", "UNKN",
         "CORPORATE", "", "", "Example Co", "2/2/2026 9:00 AM", "frontdesk.demo", "", ""],
    ]
    with (OUT / "future-reservations.csv").open("w", newline="") as fh:
        csv.writer(fh, quoting=csv.QUOTE_ALL).writerows([header] + rows)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    hotel_statistics(); in_house(); future_reservations()
    print("wrote", *sorted(p.name for p in OUT.iterdir()))
