# Hotel Ops MCP

**Let Claude (or any AI assistant that speaks MCP) answer questions about your hotel, using the reports your PMS already exports.**

> "Who's arriving after 10 tonight?"
> "What was our occupancy, ADR and RevPAR last weekend?"
> "Write today's manager's report email to ownership."
> "Draft a reply to this corporate RFP."

Hotel Ops MCP is a free, open-source [Model Context Protocol](https://modelcontextprotocol.io) server. You export reports from your property management system (PMS) into a folder, and the assistant gets tools to read them. No PMS API access, no vendor approval and no cloud service needed.

**Status:** early (v0.4). Works with CSV and Excel reservation exports, and has built-in support for **choiceADVANTAGE** (used by Choice Hotels brands). Built by a hotel operator for hotel operators — feedback and parsers for more PMS formats are very welcome.

---

## What it can do

| Tool | What you get |
|---|---|
| `arrivals` / `departures` / `in_house` | Guest lists for any date, with room, room type, ETA, rate and source |
| `late_arrivals` | Guests not yet arrived with an ETA after a given time |
| `find_reservation` | Look up by guest name, confirmation number or room |
| `performance` | Occupancy, ADR, RevPAR and room revenue for any date range, night by night |
| `hotel_statistics` | Official occupancy, ADR, RevPAR and revenue from your PMS's statistics report, compared with last year |
| `manager_report` | Tonight + month-to-date KPIs, arrivals/departures/stayovers, business mix, 7-night outlook |
| `property_facts` | Your hotel's facts (rooms, amenities, policies, nearby) for RFPs and guest replies |
| `report_status` / `reload_reports` | See what was loaded; re-read after a new export |

It also includes two ready-made prompts: **draft_rfp_response** and **daily_manager_email**.

## Privacy first

- Everything runs **on your own computer**. Report files are never uploaded anywhere by this tool.
- What a tool returns is sent to the AI assistant you connect it to, so **guest names are shown as initials by default** (`M. L.`). Use `--guest-names full` to show full names, or `--guest-names hidden` to remove them.
- Never commit real guest data to this repository or attach it to issues. The sample data in `examples/` is entirely made up.

## Quick start (about 5 minutes)

**Windows, one line:** open PowerShell and run

```powershell
irm https://raw.githubusercontent.com/dhruvin-panchal/hotel-ops-mcp/main/scripts/install-windows.ps1 | iex
```

It asks for your hotel's name and room count, installs [uv](https://docs.astral.sh/uv/), creates `Documents\hotel-reports`, adds hotel-ops to Claude Desktop (your existing config is backed up first) and opens the one-click choiceADVANTAGE button page. Restart Claude Desktop when it says DONE.

**Any computer, step by step:**

### 1. Install

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) (a one-line install). Then check it works with the built-in sample hotel:

```bash
git clone https://github.com/dhruvin-panchal/hotel-ops-mcp
cd hotel-ops-mcp
uv run hotel-ops-mcp --reports examples/sample-hotel --check
```

### 2. Export your reports

From your PMS, export your **reservation list** (or arrivals and in-house reports) as **CSV or Excel**, covering the dates you care about. Save them into one folder, for example `Documents/hotel-reports`.

Copy `examples/sample-hotel/hotel-ops.toml` into that folder and fill in your hotel's name, **total rooms** (needed for occupancy and RevPAR) and facts.

Check the folder:

```bash
uv run hotel-ops-mcp --reports ~/Documents/hotel-reports --check
```

If a file says *format not recognised*, see [Adding your PMS](#adding-your-pms).

### 3. Connect to Claude Desktop

Open Claude Desktop → **Settings → Developer → Edit Config** and add:

```json
{
  "mcpServers": {
    "hotel-ops": {
      "command": "uv",
      "args": [
        "run", "--directory", "/full/path/to/hotel-ops-mcp",
        "hotel-ops-mcp", "--reports", "/full/path/to/hotel-reports"
      ]
    }
  }
}
```

Restart Claude Desktop and ask: *"Using hotel-ops, give me today's manager's report."*

Each morning, export fresh reports into the same folder. The tools notice new or changed files on their own; see [Hands-free daily updates](#hands-free-daily-updates) to automate even that.

## Supported PMS reports

### choiceADVANTAGE (Choice Hotels brands)

In choiceADVANTAGE go to **Run → Reports**, open the report, tick **Generate report as .CSV file**, click **Submit**, and save the file into your reports folder:

| Report | Gives the assistant |
|---|---|
| **In House List** | Who's staying tonight, with rooms, rates, sources and departure dates |
| **Future Reservations** (set *From/To Arrival Date*, e.g. the next 30 days) | Upcoming arrivals and the on-the-books outlook |
| **Hotel Statistics** (pick a date range, e.g. month to date) | Official occupancy, ADR, RevPAR and revenue, with last year's numbers |

**One-click export button.** Open [`scripts/hotel-ops-button.html`](scripts/hotel-ops-button.html) in Chrome (the Windows installer opens it for you) and drag the button to your bookmarks bar. While signed in to choiceADVANTAGE, one click runs all three reports as CSV and saves them to Downloads as `hotel-ops-in-house.csv`, `hotel-ops-future.csv` (next 30 days) and `hotel-ops-stats-mtd.csv` (month to date). The button only talks to choiceADVANTAGE; the source is in [`scripts/choice-advantage-export.js`](scripts/choice-advantage-export.js).

Exporting by hand instead? Every export is called `report.csv`, so save them with clearer names (`in-house.csv`, `future.csv`, `stats-mtd.csv`) or let them number themselves — the tool recognises each report by its columns. Re-export daily and replace the old files so cancellations drop off.

### Hands-free daily updates

Add this to `hotel-ops.toml` and the tools pick up new exports by themselves:

```toml
[import]
from = "~/Downloads"
```

Any file named `hotel-ops-*.csv` (for example `hotel-ops-in-house.csv`) that lands in that folder is moved into your reports folder, replacing yesterday's copy, and the data reloads on the next question — no "reload" needed. For snapshot reports like the In House List and Future Reservations, only the newest export is used, so checked-out guests and cancelled bookings drop off automatically.

Pair this with any tool that saves the exports each morning under those names (a browser automation, a scheduled AI agent, or a PMS that emails reports), and the assistant always has today's data.

### Any other PMS (generic reader)

The built-in **generic parser** understands most reservation exports. It finds the header row even when the report has a title block above it, skips totals rows, and recognises common column names, such as:

- **Guest:** Guest, Guest Name, Name — or First Name + Last Name
- **Dates:** Arrival / Check In, Departure / Check Out
- **Other:** Confirmation, Status, Room, Room Type, Rate, ETA, Source / Market Segment / Channel, Adults

Dates like `12/24/2026`, `2026-12-24` and `24-Dec-2026`, and money like `$1,234.50`, are all handled.

## Adding your PMS

If your PMS export isn't recognised, or needs special handling, you can add a parser — usually about 50 lines of Python. See [CONTRIBUTING.md](CONTRIBUTING.md). **Even if you don't code, you can help:** open an issue with the column headers of your export (no guest data) and which PMS it comes from.

## Roadmap

- Parsers for more PMS formats (Opera, Cloudbeds, Mews, RoomKey, Hilton OnQ and others — contributions wanted)
- PDF report support
- Night audit / financial report parsing (revenue by department, taxes, payments)
- Pace and pickup reports compared with last year
- Publish to PyPI for `uvx hotel-ops-mcp` with no clone needed

## License

[Apache-2.0](LICENSE). Not affiliated with any hotel brand or PMS vendor. Product names are used only to describe compatibility.
