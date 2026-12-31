FIXED_DISCOUNTS = {"MINUS5": 5.0, "MINUS20": 20.0}
PERCENT_DISCOUNTS = {"SAVE10": 10, "HALF": 50}


def line_total(price, qty):
    return round(price * qty, 2)


def apply_discount(total, code):
    if code in FIXED_DISCOUNTS:
        total = total - FIXED_DISCOUNTS[code]
    elif code in PERCENT_DISCOUNTS:
        total = total * (1 - PERCENT_DISCOUNTS[code] / 100)
    return round(max(total, 0.0), 2)
