# Contributing

Thanks for helping hotel teams get more out of AI! Contributions from hotel operators are just as welcome as code.

## The golden rule: no real guest data

Never put real guest names, contact details, confirmation numbers or payment information in commits, issues, tests or screenshots. Use made-up data, like `scripts/make_sample_data.py` does. Pull requests containing real guest data will be closed and the data purged.

## Easy ways to help (no coding)

- **Share your PMS's export format.** Open a [new PMS format issue](../../issues/new?template=new_pms_parser.md) with the PMS name, report name and column headers. Replace every value with fake data.
- **Tell us what questions you ask every day** that the tools can't answer yet.
- **Improve the docs**, especially setup steps for your PMS.

## Adding a parser for your PMS

1. Put a **fake** example export in `tests/fixtures/<pms-name>/` (same columns and layout as the real one, invented values).
2. Create `src/hotel_ops_mcp/parsers/<pms_name>.py` with a class that has:
   - `name`: a short id, e.g. `"cloudbeds"`
   - `can_parse(path, headers) -> bool`: return True only for this PMS's layout (check distinctive column names)
   - `parse(path) -> list[Reservation]`: the helpers in `parsers/base.py` (`read_rows`, `parse_date`, `parse_money`, `parse_status`, `parse_time`) handle most of the work
3. Register it in `parsers/__init__.py`, **above** `GenericParser`.
4. Add a test in `tests/` that parses your fixture and checks a few reservations.
5. Run the tests and open a pull request.

Often the generic parser almost works and only needs a new column alias in `COLUMN_ALIASES` (`parsers/generic.py`). That's a perfect first pull request.

## Development setup

```bash
git clone https://github.com/dhruvin-panchal/hotel-ops-mcp
cd hotel-ops-mcp
uv sync --extra dev
uv run pytest
```

Or with plain pip: `pip install -e ".[dev]"` and `pytest`.

## Pull request checklist

- [ ] Tests pass (`uv run pytest`)
- [ ] No real guest data anywhere
- [ ] New behaviour has a test
- [ ] README updated if users will notice the change

Issues labelled **good first issue** are a great place to start.
