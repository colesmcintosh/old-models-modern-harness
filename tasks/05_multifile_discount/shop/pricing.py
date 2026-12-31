FIXED_DISCOUNTS = {"MINUS5": 5.0, "MINUS20": 20.0}


def line_total(price, qty):
    return round(price * qty, 2)


def apply_discount(total, code):
    if code in FIXED_DISCOUNTS:
        total = total - FIXED_DISCOUNTS[code]
    return round(max(total, 0.0), 2)
