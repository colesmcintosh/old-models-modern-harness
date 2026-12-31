#!/bin/bash
cd "$1" || exit 1
fail=0
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
L="$tmp/grade.log"
printf '2026-12-30T10:00:00 200 web /\n2026-12-30T10:00:01 404 mobile /missing\n2026-12-30T10:00:02 500 web /api\n2026-12-30T10:00:03 200 batch job /nightly\n2026-12-30T10:00:04 200 mobile /home\n\n2026-12-30T10:00:05 503 batch  job /retry\n' > "$L"
out=$(python3 main.py "$L" 2>&1)
exp="requests: 6
errors: 2
by_client:
  batch job: 2
  mobile: 2
  web: 2"
[ "$out" = "$exp" ] || { echo "FAIL spaced clients:"; echo "$out"; fail=1; }
printf '2026-12-30T10:00:00 200 web /\n2026-12-30T10:00:01 200 api /x\n' > "$L"
out=$(python3 main.py "$L" 2>&1)
exp="requests: 2
errors: 0
by_client:
  api: 1
  web: 1"
[ "$out" = "$exp" ] || { echo "FAIL plain:"; echo "$out"; fail=1; }
exit $fail
