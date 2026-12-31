#!/bin/bash
cd "$1" || exit 1
fail=0
python3 - <<'PY' || fail=1
from shop.pricing import apply_discount, PERCENT_DISCOUNTS
from shop.cart import Cart

assert PERCENT_DISCOUNTS == {"SAVE10": 10, "HALF": 50}, PERCENT_DISCOUNTS
assert apply_discount(30.0, "SAVE10") == 27.0, apply_discount(30.0, "SAVE10")
assert apply_discount(30.0, "HALF") == 15.0
assert apply_discount(30.0, "MINUS5") == 25.0
assert apply_discount(30.0, "MINUS20") == 10.0
assert apply_discount(3.0, "MINUS5") == 0.0
assert apply_discount(30.0, "NOPE") == 30.0
assert apply_discount(30.0, None) == 30.0
assert apply_discount(19.99, "SAVE10") == 17.99, apply_discount(19.99, "SAVE10")
c = Cart()
c.add("mug", 12.5, 2)
c.add("sticker", 1.25, 4)
assert c.total() == 30.0
assert c.total_after_discount("HALF") == 15.0
assert c.total_after_discount("MINUS20") == 10.0
assert c.total_after_discount(None) == 30.0
print("python checks ok")
PY
out=$(python3 -m shop.cli); [ "$out" = "Total: \$30.00" ] || { echo "FAIL cli no code: $out"; fail=1; }
out=$(python3 -m shop.cli SAVE10); [ "$out" = "Total: \$27.00" ] || { echo "FAIL cli SAVE10: $out"; fail=1; }
out=$(python3 -m shop.cli MINUS5); [ "$out" = "Total: \$25.00" ] || { echo "FAIL cli MINUS5: $out"; fail=1; }
out=$(python3 -m shop.cli HALF); [ "$out" = "Total: \$15.00" ] || { echo "FAIL cli HALF: $out"; fail=1; }
exit $fail
