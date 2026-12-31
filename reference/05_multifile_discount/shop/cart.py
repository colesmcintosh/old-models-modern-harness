from shop.pricing import apply_discount, line_total


class Cart:
    def __init__(self):
        self.items = []

    def add(self, name, price, qty=1):
        self.items.append((name, price, qty))

    def total(self):
        return round(sum(line_total(p, q) for _, p, q in self.items), 2)

    def total_after_discount(self, code):
        return apply_discount(self.total(), code)
