#!/usr/bin/env python3
"""Compatibility entry point. New experiments should use run.py --config config.toml."""
import argparse
import copy
import json
import os
import sys
import tempfile

import run


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="config.toml")
    ap.add_argument("--models", required=True, help="comma-separated OpenRouter model slugs")
    ap.add_argument("--tasks", default="", help="comma-separated task names or globs")
    ap.add_argument("--parallel", type=int)
    ap.add_argument("--timeout", type=float)
    ap.add_argument("--bundle")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    try:
        cfg = run.load_config(a.config)
    except (OSError, ValueError) as e:
        ap.error(str(e))

    # JSON strings and arrays are also valid TOML for the values written here.
    def value(v):
        return json.dumps(v)

    lines = []
    names = {m["slug"]: m for m in cfg["models"]}
    for slug in a.models.split(","):
        lines.append("[[models]]")
        lines.append("slug = " + value(slug))
        if slug in names:
            lines.append("display_name = " + value(names[slug]["display_name"]))
        lines.append("")
    cfg["tasks"]["select"] = a.tasks.split(",") if a.tasks else cfg["tasks"]["select"]
    if a.parallel is not None:
        cfg["execution"]["concurrency"] = a.parallel
    if a.timeout is not None:
        cfg["execution"]["timeout_seconds"] = a.timeout
    if a.bundle is not None:
        cfg["harness"]["prompt_bundle"] = a.bundle

    def table(path, data):
        lines.append("[" + path + "]")
        for k, v in data.items():
            if not isinstance(v, dict):
                lines.append(json.dumps(k) + " = " + value(v))
        lines.append("")
        for k, v in data.items():
            if isinstance(v, dict):
                table(path + "." + json.dumps(k), v)

    for key in ("tasks", "harness", "execution", "limits", "output", "leaderboard"):
        table(key, copy.deepcopy(cfg[key]))
    with tempfile.TemporaryDirectory(prefix="ori-config-") as td:
        path = os.path.join(td, "config.toml")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        args = ["--config", path]
        if a.dry_run:
            args.append("--dry-run")
        return run.main(args)


if __name__ == "__main__":
    sys.exit(main())
