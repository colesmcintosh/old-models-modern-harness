# Task: parse durations

Create `duration.py` with:

```python
def parse_duration(text: str) -> int: ...
```

It converts a human duration string into a whole number of seconds.

Format:
- One or more components, each a non-negative integer followed by a unit: `d` (days), `h` (hours), `m` (minutes), `s` (seconds).
- Components appear in the order d, h, m, s, and each unit appears at most once. They may be separated by spaces.
- Examples: `"1h30m"` -> 5400, `"2d 4h"` -> 187200, `"45s"` -> 45, `"1d2h3m4s"` -> 93784, `"0s"` -> 0.
- Leading and trailing whitespace is ignored.

Raise `ValueError` for invalid input, including: empty string, a number without a unit (`"10"`), a unit without a number (`"h"`), unknown units (`"5w"`), repeated units (`"1h2h"`), units out of order (`"30m1h"`), negative numbers, decimals (`"1.5h"`), and any other stray characters.
