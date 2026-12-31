import csv


def build_report(path):
    rows = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)
    totals = {}
    counts = {}
    for r in rows:
        region = r["region"].strip()
        qty = int(r["quantity"])
        price = float(r["price"])
        amount = qty * price
        if r.get("discount"):
            amount = amount * (1 - float(r["discount"]) / 100)
        if region not in totals:
            totals[region] = 0.0
            counts[region] = 0
        totals[region] += amount
        counts[region] += 1
    lines = []
    grand = 0.0
    for region in sorted(totals):
        lines.append(f"{region}: ${totals[region]:.2f} ({counts[region]} orders)")
        grand += totals[region]
    lines.append(f"TOTAL: ${grand:.2f}")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    print(build_report(sys.argv[1]))
