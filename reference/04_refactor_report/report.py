import csv


def read_rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def row_amount(r):
    amount = int(r["quantity"]) * float(r["price"])
    if r.get("discount"):
        amount *= 1 - float(r["discount"]) / 100
    return amount


def aggregate(rows):
    totals, counts = {}, {}
    for r in rows:
        region = r["region"].strip()
        totals[region] = totals.get(region, 0.0) + row_amount(r)
        counts[region] = counts.get(region, 0) + 1
    return totals, counts


def format_report(totals, counts):
    lines = [f"{region}: ${totals[region]:.2f} ({counts[region]} orders)" for region in sorted(totals)]
    lines.append(f"TOTAL: ${sum(totals.values()):.2f}")
    return "\n".join(lines)


def build_report(path):
    totals, counts = aggregate(read_rows(path))
    return format_report(totals, counts)


if __name__ == "__main__":
    import sys
    print(build_report(sys.argv[1]))
