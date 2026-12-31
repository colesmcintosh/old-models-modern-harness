#!/usr/bin/env python3
"""Grade a work directory for one task with the hidden tests.

Usage: grade.py <task> <workdir>
       grade.py --reference [task ...]
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache")


def python_executable():
    venv = os.path.join(ROOT, ".venv", "bin", "python")
    return venv if os.path.isfile(venv) else sys.executable


def python_env():
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    bindir = os.path.dirname(os.path.abspath(python_executable()))
    env["PATH"] = bindir + os.pathsep + env.get("PATH", "")
    return env


def grade(task, work, timeout=120):
    hidden = os.path.join(ROOT, "hidden", task)
    work = os.path.abspath(work)
    env = python_env()
    env.pop("OPENROUTER_API_KEY", None)
    with tempfile.TemporaryDirectory(prefix="ori-grade-") as td:
        checkout = os.path.join(td, "work")
        reference = os.path.join(ROOT, "reference", task)
        if os.path.realpath(work) == os.path.realpath(reference):
            shutil.copytree(os.path.join(ROOT, "tasks", task), checkout, ignore=IGNORE)
            shutil.copytree(work, checkout, dirs_exist_ok=True, ignore=IGNORE)
        else:
            shutil.copytree(work, checkout, symlinks=True, ignore=IGNORE)
        if os.path.exists(os.path.join(hidden, "test_hidden.py")):
            destination = os.path.join(checkout, "test_hidden.py")
            if os.path.lexists(destination):
                if os.path.isdir(destination) and not os.path.islink(destination):
                    shutil.rmtree(destination)
                else:
                    os.unlink(destination)
            shutil.copy(os.path.join(hidden, "test_hidden.py"), destination)
            cmd = [python_executable(), "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_hidden.py"]
        elif os.path.exists(os.path.join(hidden, "grade.sh")):
            cmd = ["bash", os.path.join(hidden, "grade.sh"), checkout]
        elif os.path.exists(os.path.join(hidden, "grade.py")):
            original = os.path.join(ROOT, "tasks", task)
            services = os.path.join(original, "config", "services.json")
            # Task 06 compares against its original configuration file.
            original_arg = services if task == "06_read_then_edit_config" else original
            cmd = [python_executable(), os.path.join(hidden, "grade.py"), checkout, original_arg]
        else:
            raise ValueError("no grader for " + task)
        p = subprocess.run(cmd, cwd=checkout, capture_output=True, text=True, timeout=timeout, env=env)
        return p.returncode == 0, (p.stdout + p.stderr)[-3000:]


def main():
    ap = argparse.ArgumentParser(description="Grade a task with its hidden tests.")
    ap.add_argument("--reference", action="store_true",
                    help="grade reference solutions (all tasks if none are named)")
    ap.add_argument("args", nargs="*")
    a = ap.parse_args()
    if a.reference:
        tasks = a.args or sorted(t for t in os.listdir(os.path.join(ROOT, "tasks"))
                                 if os.path.isdir(os.path.join(ROOT, "tasks", t)))
        failed = False
        for task in tasks:
            ok, out = grade(task, os.path.join(ROOT, "reference", task))
            print(task, "PASS" if ok else "FAIL")
            if not ok:
                print(out)
            failed |= not ok
        return 1 if failed else 0
    if len(a.args) != 2:
        ap.error("expected <task> <workdir>")
    ok, out = grade(a.args[0], a.args[1])
    print(out)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
