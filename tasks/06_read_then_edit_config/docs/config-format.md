# Config format

`config/services.json` has a top-level object `services`. Each service has an `owner` and a `regions` object keyed by region code.

Every region entry must have:
- `endpoint`: `https://<region>.<service>.example.com`
- `replicas`: a positive integer

Region entries may need more fields. See `regions.md`.
