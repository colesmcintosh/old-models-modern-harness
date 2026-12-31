import pytest

from duration import parse_duration


@pytest.mark.parametrize("text,secs", [("1h30m", 5400), ("2d 4h", 187200), ("45s", 45), ("1d2h3m4s", 93784),
                                       ("0s", 0), ("  10m  ", 600), ("3h", 10800), ("1d 1s", 86401),
                                       ("90m", 5400), ("2d", 172800)])
def test_valid(text, secs):
    assert parse_duration(text) == secs


@pytest.mark.parametrize("text", ["", "   ", "10", "h", "5w", "1h2h", "30m1h", "-5m", "1.5h", "1h!", "abc",
                                  "1h 30", "d1", "1hh"])
def test_invalid(text):
    with pytest.raises(ValueError):
        parse_duration(text)
