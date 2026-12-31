import sys

from shop.cart import Cart

DEMO_ITEMS = [("mug", 12.50, 2), ("sticker", 1.25, 4)]


def main(argv):
    cart = Cart()
    for name, price, qty in DEMO_ITEMS:
        cart.add(name, price, qty)
    code = argv[1] if len(argv) > 1 else None
    print(f"Total: ${cart.total_after_discount(code):.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
