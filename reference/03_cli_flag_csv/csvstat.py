import csv
import json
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
    args = list(argv[1:])
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]
    if len(args) < 1:
        print("usage: csvstat.py <file.csv>", file=sys.stderr)
        return 2
    stats = column_stats(args[0])
    if as_json:
        out = {c: {k: round(v, 2) for k, v in s.items()} for c, s in stats.items()}
        print(json.dumps(out))
        return 0
    for col, s in stats.items():
        print(f"{col}: min={s['min']:.2f} max={s['max']:.2f} mean={s['mean']:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
