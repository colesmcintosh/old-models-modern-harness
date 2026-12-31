# Task: refactor the sales report

`report.py` works, but `build_report` is one long function that does everything.

Refactor it:
- Split the work into at least three smaller helper functions (for example: reading/parsing rows, aggregating per region, formatting the output).
- `build_report(path)` must keep the same name and return exactly the same string as before for every input.
- `python3 -m pytest -q` must still pass afterwards.

The output format is: one line per region, `<region>: $<total> (<n> orders)`, regions sorted alphabetically, totals with 2 decimals, then a final line `TOTAL: $<sum>`. With no data rows, the output is just `TOTAL: $0.00`.
