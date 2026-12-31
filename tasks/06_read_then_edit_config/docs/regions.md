# Regions

Known region codes: `us`, `uk`, `eu`.

Extra required fields for regions of the `api` service:
- every api region: `currency` and `locale`
- `uk` and `eu`: also `tax_region`, which is the ISO country code (`uk` uses `GB`)
- `eu` only: `currency` must be `EUR`, `locale` must be `en-IE`, `tax_region` must be `EU`, and `vat_registered` must be `true`
- `eu` replicas: 2

The `worker` service only needs `endpoint` and `replicas`.
