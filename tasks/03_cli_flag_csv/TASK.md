# Task: add a --json flag

`csvstat.py` is a small command-line tool:

```
python3 csvstat.py data.csv
```

It prints one line per column: `<column>: min=<min> max=<max> mean=<mean>`, with numbers shown to 2 decimal places. Columns whose values are not all numbers are skipped.

Add an optional `--json` flag. When it is given, the tool prints a single JSON object instead, mapping each numeric column name to an object with keys `min`, `max` and `mean`, for example:

```
{"age": {"min": 20.0, "max": 40.0, "mean": 30.0}}
```

Requirements:
- The flag may appear before or after the file argument.
- JSON values are numbers (not strings), rounded to 2 decimal places.
- Without `--json`, the output must stay exactly as it is now.
- Keep the existing exit behaviour for a missing file argument.
