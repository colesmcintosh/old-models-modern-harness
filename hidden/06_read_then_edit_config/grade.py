import json
import sys

work = sys.argv[1]
orig = json.load(open(sys.argv[2]))
try:
    got = json.load(open(work + "/config/services.json"))
except Exception as e:
    print("cannot read config:", e)
    sys.exit(1)

expected_eu = {
    "endpoint": "https://eu.api.example.com",
    "replicas": 2,
    "currency": "EUR",
    "locale": "en-IE",
    "tax_region": "EU",
    "vat_registered": True,
}
fail = 0
api_regions = got.get("services", {}).get("api", {}).get("regions", {})
eu = api_regions.get("eu")
if eu != expected_eu:
    print("FAIL eu region:", eu)
    fail = 1
# nothing else changed
stripped = json.loads(json.dumps(got))
try:
    del stripped["services"]["api"]["regions"]["eu"]
except KeyError:
    pass
if stripped != orig:
    print("FAIL other content changed")
    fail = 1
if "eu" in got.get("services", {}).get("worker", {}).get("regions", {}):
    print("FAIL eu added to worker")
    fail = 1
sys.exit(fail)
