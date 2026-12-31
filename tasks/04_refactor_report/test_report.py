from report import build_report


def test_sample():
    assert build_report("sales.csv") == "East: $4.95 (1 orders)\nWest: $29.00 (2 orders)\nTOTAL: $33.95"
