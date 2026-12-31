#!/bin/bash
# usage: grade.sh <workdir>
cd "$1" || exit 1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
F="$tmp/grade.csv"
cat > "$F" <<'CSV'
city,temp,rain
oslo,-3,10.5
lima,22,0
cairo,35.456,1.25
CSV
fail=0
check() { if ! eval "$2"; then echo "FAIL: $1"; fail=1; fi; }

out=$(python3 csvstat.py "$F"); rc=$?
check "text output unchanged" '[ "$out" = "temp: min=-3.00 max=35.46 mean=18.15
rain: min=0.00 max=10.50 mean=3.92" ]'
check "text exit code" '[ $rc -eq 0 ]'

for args in "--json $F" "$F --json"; do
  out=$(python3 csvstat.py $args); rc=$?
  check "json exit $args" '[ $rc -eq 0 ]'
  echo "$out" | python3 -c '
import json, sys
d = json.load(sys.stdin)
assert set(d) == {"temp", "rain"}, d
assert d["temp"] == {"min": -3.0, "max": 35.46, "mean": 18.15}, d
assert d["rain"] == {"min": 0.0, "max": 10.5, "mean": 3.92}, d
for c in d.values():
    for v in c.values():
        assert isinstance(v, (int, float)) and not isinstance(v, bool), v
' || { echo "FAIL: json content ($args): $out"; fail=1; }
done

python3 csvstat.py --json >/dev/null 2>&1; rc=$?
check "missing arg exit code" '[ $rc -eq 2 ]'
exit $fail
