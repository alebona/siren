"""Script for the Marketplace GIF. Starts with no siren() calls: add them while recording."""


def load_orders():
    return [
        {"id": 1, "customer": "Ana", "total": 120.0, "paid": True},
        {"id": 2, "customer": "Bruno", "total": 89.9, "paid": False},
        {"id": 3, "customer": "Carla", "total": 250.5, "paid": True},
    ]


def apply_discount(total, percent):
    return round(total * (1 - percent / 100.0), 2)


orders = load_orders()
paid = [o for o in orders if o["paid"]]
revenue = sum(o["total"] for o in paid)

for order in orders:
    final = apply_discount(order["total"], 10)

print("done")
