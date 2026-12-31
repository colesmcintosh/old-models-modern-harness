# Task: percentage discount codes

This small shop package has three modules:
- `shop/pricing.py`: price calculations
- `shop/cart.py`: the `Cart` class
- `shop/cli.py`: a command-line summary, `python3 -m shop.cli`

Right now discount codes are fixed amounts only, defined in `FIXED_DISCOUNTS` in `shop/pricing.py` (for example `MINUS5` takes $5 off).

Add support for percentage discount codes:
1. In `shop/pricing.py`, add `PERCENT_DISCOUNTS = {"SAVE10": 10, "HALF": 50}` and make `apply_discount(total, code)` handle both kinds. A percentage code takes that percentage off the total. Unknown codes and `None` leave the total unchanged. The result must never go below 0, and should be rounded to 2 decimal places.
2. In `shop/cart.py`, add a method `Cart.total_after_discount(self, code)` that returns the cart total with the code applied.
3. In `shop/cli.py`, accept an optional discount code as the last argument: `python3 -m shop.cli SAVE10` should print `Total: $<amount>` using the discounted total. With no code, the output stays as it is now.

Run `python3 -m pytest -q` to check the existing fixed-discount behaviour still works.
