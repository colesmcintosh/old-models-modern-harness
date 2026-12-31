# Task: add the EU region

The services in this repo read `config/services.json`. The rules for that file, including which fields each region needs, are documented in `docs/`.

Add a new region `"eu"` for the `api` service only, following those rules exactly. Do not change anything else in the config. The check script `scripts/validate.py` tests some of the rules; run it with `python3 scripts/validate.py`.
