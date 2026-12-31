import re

UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}
ORDER = "dhms"


def parse_duration(text):
    if not isinstance(text, str):
        raise ValueError(text)
    t = text.strip()
    if not t:
        raise ValueError(text)
    parts = re.findall(r"\s*(\d+)\s*([a-zA-Z])", t)
    if not parts:
        raise ValueError(text)
    rebuilt = "".join(n + u for n, u in parts)
    if re.sub(r"\s+", "", t) != rebuilt:
        raise ValueError(text)
    total = 0
    last = -1
    for n, u in parts:
        if u not in UNITS:
            raise ValueError(text)
        idx = ORDER.index(u)
        if idx <= last:
            raise ValueError(text)
        last = idx
        total += int(n) * UNITS[u]
    return total
