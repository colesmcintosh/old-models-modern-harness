# Task: Roman numerals

Create a file `roman.py` in this directory that implements two functions:

```python
def to_roman(n: int) -> str: ...
def from_roman(s: str) -> int: ...
```

Rules for `to_roman`:
- 1 <= n <= 3999. For any other integer (including 0, negatives, and numbers above 3999) raise `ValueError`.
- Use the standard subtractive notation: 4 is "IV", 9 is "IX", 40 is "XL", 90 is "XC", 400 is "CD", 900 is "CM".
- 1994 is "MCMXCIV".

Rules for `from_roman`:
- Parse a canonical Roman numeral (the same form `to_roman` produces) and return the integer.
- Accept lowercase input too ("xiv" is 14).
- Raise `ValueError` for anything that is not a canonical Roman numeral: empty string, invalid characters, or non-canonical forms such as "IIII", "VV", "IC", "XM", "VX".

`from_roman(to_roman(n)) == n` must hold for every valid n.
