# Task: wrong totals in the log pipeline

This repo summarizes request logs:
- `parser.py` parses log lines,
- `stats.py` aggregates them,
- `main.py` ties them together: `python3 main.py sample.log`.

The summary is wrong for some logs: requests from certain clients are missing from the counts. Find and fix the bug. Keep the output format exactly the same:

```
requests: <n>
errors: <n>
by_client:
  <client>: <n>
```

with clients sorted alphabetically. `errors` counts requests whose status is 500 or higher.
