import csv
import sys


def column_stats(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    stats = {}
    if not rows:
        return stats
    for col in rows[0].keys():
        try:
            vals = [float(r[col]) for r in rows]
        except ValueError:
            continue
        stats[col] = {
            "min": min(vals),
            "max": max(vals),
            "mean": sum(vals) / len(vals),
        }
    return stats


def main(argv):
    if len(argv) < 2:
        print("usage: csvstat.py <file.csv>", file=sys.stderr)
        return 2
    stats = column_stats(argv[1])
    for col, s in stats.items():
        print(f"{col}: min={s['min']:.2f} max={s['max']:.2f} mean={s['mean']:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
