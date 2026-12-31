import ast
import inspect

import report
from report import build_report


def write(tmp_path, text):
    p = tmp_path / "s.csv"
    p.write_text(text)
    return str(p)


def test_discount_and_sort(tmp_path):
    p = write(tmp_path, "region,quantity,price,discount\nWest,2,10.00,\nEast,1,5.50,10\nWest,3,4.00,25\n")
    assert build_report(p) == "East: $4.95 (1 orders)\nWest: $29.00 (2 orders)\nTOTAL: $33.95"


def test_region_whitespace(tmp_path):
    p = write(tmp_path, "region,quantity,price,discount\n North ,1,2.00,\nNorth,1,3.00,50\n")
    assert build_report(p) == "North: $3.50 (2 orders)\nTOTAL: $3.50"


def test_empty(tmp_path):
    p = write(tmp_path, "region,quantity,price,discount\n")
    assert build_report(p) == "TOTAL: $0.00"


def test_many_regions(tmp_path):
    p = write(tmp_path, "region,quantity,price,discount\nb,2,1.25,\na,1,0.10,\nc,4,2.00,50\n")
    assert build_report(p) == "a: $0.10 (1 orders)\nb: $2.50 (1 orders)\nc: $4.00 (1 orders)\nTOTAL: $6.60"


def test_was_split_into_helpers():
    tree = ast.parse(inspect.getsource(report))
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    assert len(funcs) >= 4, f"expected build_report plus at least 3 helpers, found {[f.name for f in funcs]}"
    main = [f for f in funcs if f.name == "build_report"]
    assert main, "build_report missing"
    assert len(main[0].body) <= 12
