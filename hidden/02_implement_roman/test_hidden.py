import pytest

from roman import from_roman, to_roman


@pytest.mark.parametrize("n,s", [(1, "I"), (3, "III"), (4, "IV"), (9, "IX"), (14, "XIV"), (40, "XL"),
                                 (44, "XLIV"), (90, "XC"), (400, "CD"), (900, "CM"), (1994, "MCMXCIV"),
                                 (3999, "MMMCMXCIX"), (2421, "MMCDXXI")])
def test_to_roman(n, s):
    assert to_roman(n) == s


@pytest.mark.parametrize("n", [0, -1, 4000, 10000])
def test_to_roman_range(n):
    with pytest.raises(ValueError):
        to_roman(n)


@pytest.mark.parametrize("s,n", [("I", 1), ("XIV", 14), ("MCMXCIV", 1994), ("xiv", 14), ("mmcdxxi", 2421),
                                 ("XLII", 42)])
def test_from_roman(s, n):
    assert from_roman(s) == n


@pytest.mark.parametrize("s", ["", "IIII", "VV", "IC", "XM", "VX", "ABC", "MMMM", "IL", "IIV", "XCX"])
def test_from_roman_invalid(s):
    with pytest.raises(ValueError):
        from_roman(s)


def test_roundtrip():
    for n in range(1, 4000):
        assert from_roman(to_roman(n)) == n
