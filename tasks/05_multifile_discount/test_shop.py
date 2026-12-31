from shop.cart import Cart
from shop.pricing import apply_discount


def test_fixed():
    assert apply_discount(30.0, "MINUS5") == 25.0
    assert apply_discount(3.0, "MINUS5") == 0.0
    assert apply_discount(30.0, "NOPE") == 30.0


def test_cart_total():
    c = Cart()
    c.add("mug", 12.5, 2)
    assert c.total() == 25.0
