VALS = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
        (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def to_roman(n):
    if not isinstance(n, int) or isinstance(n, bool) or n < 1 or n > 3999:
        raise ValueError(n)
    out = []
    for v, s in VALS:
        while n >= v:
            out.append(s)
            n -= v
    return "".join(out)


def from_roman(s):
    if not isinstance(s, str) or not s:
        raise ValueError(s)
    u = s.upper()
    total = 0
    i = 0
    vals = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    while i < len(u):
        if u[i] not in vals:
            raise ValueError(s)
        if i + 1 < len(u) and u[i + 1] in vals and vals[u[i]] < vals[u[i + 1]]:
            total += vals[u[i + 1]] - vals[u[i]]
            i += 2
        else:
            total += vals[u[i]]
            i += 1
    if not 1 <= total <= 3999 or to_roman(total) != u:
        raise ValueError(s)
    return total
