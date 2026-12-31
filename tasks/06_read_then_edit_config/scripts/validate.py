import json
import sys

cfg = json.load(open("config/services.json"))
ok = True
for name, svc in cfg["services"].items():
    for region, r in svc["regions"].items():
        for field in ("endpoint", "replicas"):
            if field not in r:
                print(f"{name}/{region}: missing {field}")
                ok = False
        if r.get("endpoint") != f"https://{region}.{name}.example.com":
            print(f"{name}/{region}: unexpected endpoint {r.get('endpoint')}")
            ok = False
print("ok" if ok else "problems found")
sys.exit(0 if ok else 1)
