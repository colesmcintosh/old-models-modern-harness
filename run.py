#!/usr/bin/env python3
"""Run a configured experiment in parallel and resume previously completed jobs."""
import argparse
import concurrent.futures
import difflib
import fcntl
import fnmatch
import glob
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

if sys.version_info < (3, 11):
    raise SystemExit("Python 3.11 or later is required.")
import tomllib

from grade import IGNORE, grade as grade_work, python_executable, python_env

ROOT = Path(__file__).resolve().parent
PLACEHOLDER = re.compile(r"\{(model|workdir|store|prompt|prompt_file|transcript)\}")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


def repo_path(value):
    p = Path(os.path.expanduser(str(value)))
    return (p if p.is_absolute() else ROOT / p).resolve()


def config_path(value):
    p = Path(os.path.expanduser(value))
    if p.is_absolute() or p.exists():
        return p.resolve()
    return (ROOT / p).resolve()


def inside(child, parent):
    try:
        Path(child).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def section(data, key, defaults):
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise ValueError("[" + key + "] must be a table")
    unknown = set(value) - set(defaults)
    if unknown:
        hint = ""
        first = sorted(unknown)[0]
        close = difflib.get_close_matches(first, defaults, n=1)
        if close:
            hint = " (did you mean " + close[0] + "?)"
        raise ValueError("unknown keys in [" + key + "]: " + ", ".join(sorted(unknown)) + hint)
    return {**defaults, **value}


def number(value, label, minimum=0, integer=False, exclusive=False):
    types = (int,) if integer else (int, float)
    if isinstance(value, bool) or not isinstance(value, types) or not math.isfinite(value):
        raise ValueError(label + " must be " + ("an integer" if integer else "a number"))
    if value < minimum or (exclusive and value == minimum):
        raise ValueError(label + " must be " + ("> " if exclusive else ">= ") + str(minimum))
    return value


def boolean(value, label):
    if not isinstance(value, bool):
        raise ValueError(label + " must be true or false")


def expand(command, values):
    # Single pass: text inserted for one placeholder is never expanded again.
    return [PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), arg) for arg in command]


def model_slug(model):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", model.replace("/", "__"))


def task_files(directory):
    files = []
    for d, ds, fs in os.walk(directory):
        ds[:] = sorted(x for x in ds if x not in ("__pycache__", ".pytest_cache", ".git"))
        for name in ds + sorted(fs):
            p = Path(d) / name
            if p.is_symlink():
                raise ValueError("symlinks are not allowed in task files: " + str(p.relative_to(ROOT)))
        for name in sorted(fs):
            files.append(Path(d) / name)
    return files


def fingerprint(cfg, task):
    h = hashlib.sha256()
    h.update(json.dumps(cfg["harness"], sort_keys=True).encode())
    for folder in (ROOT / "tasks" / task, ROOT / "hidden" / task):
        for p in task_files(folder):
            h.update(str(p.relative_to(ROOT)).encode() + b"\0")
            h.update(p.read_bytes() + b"\0")
    return h.hexdigest()


def load_config(path="config.toml"):
    path = config_path(str(path))
    with open(path, "rb") as f:
        data = tomllib.load(f)
    unknown = set(data) - {"models", "tasks", "harness", "execution", "limits", "output", "leaderboard"}
    if unknown:
        raise ValueError("unknown config sections: " + ", ".join(sorted(unknown)))

    models = []
    raw_models = data.get("models")
    if not isinstance(raw_models, list) or not raw_models:
        raise ValueError("config must define at least one [[models]] entry")
    seen = set()
    for m in raw_models:
        if isinstance(m, str):
            m = {"slug": m}
        if not isinstance(m, dict) or set(m) - {"slug", "display_name"}:
            raise ValueError("each model needs a slug and may have a display_name")
        slug = m.get("slug")
        if not isinstance(slug, str) or not slug.strip() or slug.startswith("-") or any(c.isspace() for c in slug):
            raise ValueError("invalid model slug: " + repr(slug))
        display = m.get("display_name", slug)
        if not isinstance(display, str) or not display.strip():
            raise ValueError("display_name must be a nonempty string")
        directory = model_slug(slug)
        if directory in (".", "..") or not NAME.fullmatch(directory):
            raise ValueError("model slug cannot be used as a directory name: " + slug)
        if directory in seen:
            raise ValueError("duplicate model or directory name: " + slug)
        seen.add(directory)
        models.append({"slug": slug, "display_name": display})

    tasks = section(data, "tasks", {"select": "all", "repeats": 1})
    number(tasks["repeats"], "tasks.repeats", 1, integer=True)
    available = sorted(p.name for p in (ROOT / "tasks").iterdir()
                       if p.is_dir() and not p.name.startswith((".", "_")))
    select = tasks["select"]
    if select == "all":
        selected = available
    else:
        patterns = [select] if isinstance(select, str) else select
        if not isinstance(patterns, list) or not patterns or not all(isinstance(x, str) and x for x in patterns):
            raise ValueError('tasks.select must be "all", a glob, or a nonempty list')
        chosen = set()
        for pattern in patterns:
            matches = [t for t in available if fnmatch.fnmatchcase(t, pattern)]
            if not matches:
                raise ValueError("no task matches " + repr(pattern))
            chosen.update(matches)
        selected = sorted(chosen)
    if not selected:
        raise ValueError("no tasks selected")

    harness = section(data, "harness", {
        "command": ["ori", "code", "--model", "{model}", "exec", "--cwd", "{workdir}",
                    "--store", "jsonl:{store}", "{prompt}"],
        "adapter": "ori",
        "prompt_bundle": "freehand",
        "prompt_suffix": "\nWork only inside the current directory, which is the repository for this task. "
                         "Edit the files directly. When you are done, reply with a short summary of what you changed.\n",
        "env": {"ORI_TELEMETRY": "0"},
    })
    command = harness["command"]
    if isinstance(command, str):
        command = shlex.split(command)
    if not isinstance(command, list) or not command or not all(isinstance(x, str) for x in command) or not command[0]:
        raise ValueError("harness.command must be a nonempty array of strings or a command string")
    harness["command"] = command
    if not any("{prompt}" in x or "{prompt_file}" in x for x in command):
        raise ValueError("harness.command must include {prompt} or {prompt_file}")
    if harness["adapter"] not in ("ori", "generic"):
        raise ValueError('harness.adapter must be "ori" or "generic"')
    if not isinstance(harness["prompt_bundle"], str):
        raise ValueError("harness.prompt_bundle must be a string")
    if not isinstance(harness["prompt_suffix"], str):
        raise ValueError("harness.prompt_suffix must be a string")
    if not isinstance(harness["env"], dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in harness["env"].items()):
        raise ValueError("harness.env must map names to strings")
    if any(k in harness["env"] for k in ("OPENROUTER_API_KEY", "ORI_PROMPT_BUNDLE")):
        raise ValueError("set OPENROUTER_API_KEY in your environment and use harness.prompt_bundle for the bundle")

    execution = section(data, "execution", {
        "concurrency": 4, "timeout_seconds": 900, "poll_seconds": 2, "grading_timeout_seconds": 120})
    number(execution["concurrency"], "execution.concurrency", 1, integer=True)
    for k in ("timeout_seconds", "poll_seconds", "grading_timeout_seconds"):
        number(execution[k], "execution." + k, 0, exclusive=True)

    limits = section(data, "limits", {"per_run_usd": 2.50, "total_usd": 18.50})
    for k, v in limits.items():
        number(v, "limits." + k, 0, exclusive=True)

    output = section(data, "output", {
        "directory": "outputs/experiment", "resume": True, "retry_errors": True,
        "keep_workdirs": True, "keep_stores": False})
    if not isinstance(output["directory"], str) or not output["directory"].strip():
        raise ValueError("output.directory must be a nonempty path")
    out = repo_path(output["directory"])
    protected = [ROOT, ROOT.parent, *[ROOT / x for x in
                 ("tasks", "hidden", "reference", "runs", "pilot_default", "pilot_freehand", ".git")]]
    if out == ROOT or any(inside(out, p) for p in protected[2:]) or inside(ROOT, out):
        raise ValueError("output.directory must be a separate directory, such as outputs/experiment")
    output["directory"] = str(out)
    for k in ("resume", "retry_errors", "keep_workdirs", "keep_stores"):
        boolean(output[k], "output." + k)

    board = section(data, "leaderboard", {"rich": True, "show_per_task": True})
    for k, v in board.items():
        boolean(v, "leaderboard." + k)

    for task in selected:
        if not NAME.fullmatch(task):
            raise ValueError("invalid task folder name: " + task)
        td = ROOT / "tasks" / task
        hd = ROOT / "hidden" / task
        prompt = td / "TASK.md"
        if not prompt.is_file() or not prompt.read_text(encoding="utf-8").strip():
            raise ValueError(task + ": missing or empty TASK.md")
        graders = [hd / x for x in ("test_hidden.py", "grade.sh", "grade.py") if (hd / x).is_file()]
        if len(graders) != 1:
            raise ValueError(task + ": hidden/" + task + " must contain exactly one of test_hidden.py, grade.sh, grade.py")
        for p in task_files(td):
            if p.name == "test_hidden.py":
                raise ValueError(task + ": hidden test found inside the task directory")
            for hidden in task_files(hd):
                if p.read_bytes() == hidden.read_bytes() and p.stat().st_size:
                    raise ValueError(task + ": task file duplicates a hidden test: " + p.name)
        g = graders[0]
        if g.suffix == ".py":
            compile(g.read_text(encoding="utf-8"), str(g), "exec")
        else:
            check = subprocess.run(["bash", "-n", str(g)], capture_output=True, text=True)
            if check.returncode:
                raise ValueError(task + ": invalid grade.sh: " + check.stderr.strip())


    return {"models": models, "tasks": tasks, "selected_tasks": selected, "harness": harness,
            "execution": execution, "limits": limits, "output": output, "leaderboard": board,
            "config_file": str(path)}


class Usage:
    """Incrementally read Ori usage logs."""
    def __init__(self, store):
        self.store = str(store)
        self.offsets = {}
        self.lock = threading.Lock()
        self.value = dict(cost=0.0, input_tokens=0, cached_tokens=0, output_tokens=0,
                          model_calls=0, side_calls=0)

    def read(self):
        with self.lock:
            for f in glob.glob(os.path.join(glob.escape(self.store), "threads", "*", "usage.jsonl")):
                with open(f, "rb") as stream:
                    stream.seek(self.offsets.get(f, 0))
                    while True:
                        line = stream.readline()
                        if not line or not line.endswith(b"\n"):
                            break
                        self.offsets[f] = stream.tell()
                        try:
                            d = json.loads(line)
                        except (ValueError, UnicodeDecodeError):
                            continue
                        u = d.get("usage") or {}
                        if u.get("kind") != "core.model_call":
                            continue
                        v = self.value
                        v["cost"] += (u.get("cost_nano_usd") or 0) / 1e9
                        du = (u.get("data") or {}).get("usage") or {}
                        v["input_tokens"] += du.get("input_tokens", 0) or 0
                        v["cached_tokens"] += ((du.get("input_tokens_details") or {}).get("cached_tokens", 0)) or 0
                        v["output_tokens"] += du.get("output_tokens", 0) or 0
                        if (d.get("model_step") or {}).get("purpose") == "step":
                            v["model_calls"] += 1
                        else:
                            v["side_calls"] += 1
            return dict(self.value)


def analyze_transcript(path):
    info = dict(tool_calls=0, tool_calls_by_name={}, failed_tool_calls=0, web_calls=0)
    if not Path(path).exists():
        return info
    with open(path, errors="replace") as f:
        for line in f:
            m = re.match(r"^## \[\d+\] tool: ([^\s(]+)", line)
            if m and "(called by" not in line:
                name = m.group(1)
                info["tool_calls"] += 1
                info["tool_calls_by_name"][name] = info["tool_calls_by_name"].get(name, 0) + 1
                if "failed" in line:
                    info["failed_tool_calls"] += 1
                if name.startswith("web_"):
                    info["web_calls"] += 1
    return info


def job_dir(out, job):
    return Path(out) / "runs" / model_slug(job["model"]) / job["task"] / ("run-" + str(job["repeat"]))


def read_results(path):
    path = Path(path)
    if path.is_dir():
        path = path / "results.jsonl"
    if path.suffix == ".json":
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError(str(path) + " must contain a JSON array")
        return data
    results = []
    if not path.exists():
        return results
    with open(path, encoding="utf-8") as f:
        lines = f.readlines()
    latest = {}
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            if i == len(lines) - 1 and not line.endswith("\n"):
                break  # interrupted final append
            raise ValueError(str(path) + ":" + str(i + 1) + ": invalid JSON")
        key = (item["model"], item["task"], item.get("repeat", 1))
        latest[key] = item
    return list(latest.values())


RETRYABLE = {"runner_error", "total_cost_cap", "interrupted"}


def plan(cfg):
    out = Path(cfg["output"]["directory"])
    fingerprints = {t: fingerprint(cfg, t) for t in cfg["selected_tasks"]}
    pending, finished = [], []
    for repeat in range(1, cfg["tasks"]["repeats"] + 1):
        for task in cfg["selected_tasks"]:
            for model in cfg["models"]:
                job = dict(model=model["slug"], display_name=model["display_name"], task=task,
                           repeat=repeat, fingerprint=fingerprints[task])
                rd = job_dir(out, job)
                result = rd / "result.json"
                if cfg["output"]["resume"] and result.is_file():
                    with open(result, encoding="utf-8") as f:
                        old = json.load(f)
                    if old.get("fingerprint") != job["fingerprint"]:
                        raise ValueError("saved result was created with different harness settings or task files: "
                                         + str(rd.relative_to(out)) + "; use a new output.directory")
                    if old.get("status") not in RETRYABLE or (
                            old.get("status") == "runner_error" and not cfg["output"]["retry_errors"]):
                        finished.append(job)
                        continue
                elif not cfg["output"]["resume"] and rd.exists():
                    raise ValueError("output.resume is false and this job already exists: "
                                     + str(rd.relative_to(out)) + "; use a new output.directory")
                pending.append(job)
    return pending, finished


def find_executable(command):
    exe = os.path.expanduser(command[0])
    if os.sep in exe:
        p = repo_path(exe)
        return str(p) if p.is_file() and os.access(p, os.X_OK) else None
    found = shutil.which(exe)
    if found:
        return os.path.abspath(found)
    local = Path.home() / ".local" / "bin" / exe
    return str(local) if local.is_file() and os.access(local, os.X_OK) else None


def signal_group(proc, sig):
    try:
        os.killpg(proc.pid, sig)
    except ProcessLookupError:
        pass


def terminate(proc):
    signal_group(proc, signal.SIGTERM)
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        pass
    signal_group(proc, signal.SIGKILL)
    proc.wait()


class Experiment:
    def __init__(self, cfg):
        self.cfg = cfg
        self.out = Path(cfg["output"]["directory"])
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.budget_hit = threading.Event()
        self.active = {}
        self.spent = 0.0
        self.results = {}
        self.done = 0

    def previous_state(self):
        # result.json is the durable record; rebuild the aggregate from these files.
        for p in sorted((self.out / "runs").glob("*/*/*/result.json")):
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
            self.results[(r["model"], r["task"], r.get("repeat", 1))] = r
            self.spent += r.get("cumulative_cost", r.get("cost", 0.0))
        # Preserve costs of attempts interrupted between saving an attempt and the final result.
        for p in sorted((self.out / "runs").glob("*/*/*/attempts.json")):
            result = p.parent / "result.json"
            attempts = json.loads(p.read_text(encoding="utf-8"))
            saved = json.loads(result.read_text(encoding="utf-8")).get("cumulative_cost", 0.0) if result.exists() else 0.0
            total = sum(a.get("cost", 0.0) for a in attempts)
            if total > saved:
                self.spent += total - saved
        self.write_aggregate()

    def write_aggregate(self):
        tmp = self.out / ".results.jsonl.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for r in sorted(self.results.values(), key=lambda x: (x["model"], x["task"], x.get("repeat", 1))):
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, self.out / "results.jsonl")

    def total(self):
        with self.lock:
            return self.spent + sum(a["usage"].read()["cost"] for a in self.active.values())

    def check_budget(self):
        if self.total() >= self.cfg["limits"]["total_usd"]:
            self.budget_hit.set()
        return self.budget_hit.is_set()

    def execute(self, job):
        key = (job["model"], job["task"], job["repeat"])
        with self.lock:
            if self.stop.is_set() or self.check_budget():
                return None
            usage_placeholder = Usage(self.out / ".unused")
            self.active[key] = {"usage": usage_placeholder, "proc": None}

        cfg = self.cfg
        h = cfg["harness"]
        rd = job_dir(self.out, job)
        rd.mkdir(parents=True, exist_ok=True)
        attempts_path = rd / "attempts.json"
        attempts = json.loads(attempts_path.read_text()) if attempts_path.exists() else []
        previous_cost = sum(a.get("cost", 0.0) for a in attempts)
        started = time.time()
        usage = None
        status = "completed"
        rc = None
        error = None
        passed = False
        gout = ""
        final_message = ""
        stderr_text = ""
        replacements = []
        usage_value = dict(cost=0.0, input_tokens=0, cached_tokens=0, output_tokens=0, model_calls=0, side_calls=0)

        def scrub(text):
            secret = os.environ.get("OPENROUTER_API_KEY")
            if secret:
                text = text.replace(secret, "<redacted>")
            for old, new in replacements:
                if old and old != os.sep:
                    text = text.replace(old, new)
            text = re.sub(r"^# Thread thr_[A-Za-z0-9]+$", "# Transcript", text, flags=re.M)
            text = re.sub(r"^- session: ses_[A-Za-z0-9]+\n", "", text, flags=re.M)
            return re.sub(r"\b(ses|thr|slc)_[A-Za-z0-9]+\b",
                          lambda m: {"ses": "<session>", "thr": "<thread>", "slc": "<slice>"}[m.group(1)], text)

        try:
            for name in ("work", "store"):
                if (rd / name).exists():
                    shutil.rmtree(rd / name)
            for name in ("transcript.md", "grade.txt", "stdout.txt", "stderr.txt"):
                (rd / name).unlink(missing_ok=True)

            temp_root = Path(tempfile.gettempdir()).resolve()
            if inside(temp_root, ROOT) or inside(temp_root, self.out):
                raise ValueError("temporary directory must be outside the repository and output directory; set TMPDIR elsewhere")
            with tempfile.TemporaryDirectory(prefix="ori-run-", dir=temp_root) as tmp:
                td = Path(tmp)
                work, store = td / "work", td / "store"
                prompt_file = td / "prompt.txt"
                shutil.copytree(ROOT / "tasks" / job["task"], work,
                                ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git"))
                store.mkdir()
                prompt = (work / "TASK.md").read_text(encoding="utf-8") + h["prompt_suffix"]
                prompt_file.write_text(prompt, encoding="utf-8")
                usage = Usage(store)
                with self.lock:
                    self.active[key]["usage"] = usage
                replacements = [
                    (str(work), "<workdir>"), (str(store), "<ori-store>"), (str(td), "<run-tmp>"),
                    (str(rd / "work"), "<workdir>"), (str(rd), "<run-dir>"),
                    (str(ROOT), "<repo>"), (str(Path.home()), "<home>")]

                env = python_env()
                env["PATH"] += os.pathsep + str(Path.home() / ".local" / "bin")
                env.update(h["env"])
                env.pop("ORI_PROMPT_BUNDLE", None)
                if h["prompt_bundle"] and h["prompt_bundle"] != "default":
                    env["ORI_PROMPT_BUNDLE"] = h["prompt_bundle"]
                values = dict(model=job["model"], workdir=str(work), store=str(store),
                              prompt=prompt, prompt_file=str(prompt_file), transcript=str(rd / "transcript.md"))
                command = expand(h["command"], values)
                executable = find_executable(h["command"])
                if not executable:
                    raise FileNotFoundError("harness executable not found: " + h["command"][0])
                command[0] = executable
                proc = None
                started = time.time()
                try:
                    with open(rd / "stdout.txt", "w") as stdout, open(rd / "stderr.txt", "w") as stderr:
                        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                                env=env, cwd=work, start_new_session=True)
                        with self.lock:
                            self.active[key]["proc"] = proc
                        while proc.poll() is None:
                            if self.stop.is_set():
                                status = "interrupted"
                            elif time.time() - started > cfg["execution"]["timeout_seconds"]:
                                status = "timeout"
                            elif usage.read()["cost"] > cfg["limits"]["per_run_usd"]:
                                status = "run_cost_cap"
                            elif self.check_budget():
                                status = "total_cost_cap"
                            if status != "completed":
                                terminate(proc)
                                break
                            try:
                                proc.wait(timeout=cfg["execution"]["poll_seconds"])
                            except subprocess.TimeoutExpired:
                                pass
                        rc = proc.wait()
                        # Stop any child processes left in the harness process group.
                        signal_group(proc, signal.SIGTERM)
                finally:
                    if proc is not None and proc.poll() is None:
                        terminate(proc)
                    if h["adapter"] == "ori" and shutil.which("pkill"):
                        subprocess.run(["pkill", "-f", "ori-code serve .*--store jsonl:" + re.escape(str(store)) + "( |$)"],
                                       capture_output=True)

                wall = time.time() - started
                stdout_text = (rd / "stdout.txt").read_text(errors="replace")
                stderr_text = (rd / "stderr.txt").read_text(errors="replace")
                final_message = stdout_text[-1500:]
                transcript = rd / "transcript.md"
                if h["adapter"] == "ori":
                    m = re.search(r"ses_[a-z0-9]+", stderr_text)
                    if m:
                        with open(transcript, "w") as f:
                            try:
                                subprocess.run([executable, "code", "debug", "dump-thread", "--store",
                                                "jsonl:" + str(store), m.group(0)],
                                               stdout=f, stderr=subprocess.STDOUT, timeout=60)
                            except (OSError, subprocess.TimeoutExpired) as e:
                                f.write("\nCould not dump transcript: " + str(e) + "\n")
                    else:
                        transcript.write_text(stdout_text, encoding="utf-8")
                else:
                    transcript.write_text(stdout_text, encoding="utf-8")
                usage_value = usage.read()
                if status == "completed":
                    if usage_value["cost"] > cfg["limits"]["per_run_usd"]:
                        status = "run_cost_cap"
                    elif rc != 0:
                        status = "harness_error"

                if work.is_dir() and not work.is_symlink() and status != "interrupted":
                    try:
                        passed, gout = grade_work(job["task"], str(work),
                                                  timeout=cfg["execution"]["grading_timeout_seconds"])
                    except Exception as e:
                        passed, gout = False, "grader error: " + str(e)
                elif status != "interrupted":
                    gout = "The harness did not leave a working directory."

                if cfg["output"]["keep_workdirs"] and work.is_dir() and not work.is_symlink():
                    shutil.copytree(work, rd / "work", symlinks=True, ignore=IGNORE)
                if cfg["output"]["keep_stores"]:
                    shutil.copytree(store, rd / "store", symlinks=True)
        except Exception as e:
            status = "runner_error"
            error = scrub(type(e).__name__ + ": " + str(e))
            wall = time.time() - started
            if usage is not None:
                try:
                    usage_value = usage.read()
                except OSError:
                    pass

        transcript = rd / "transcript.md"
        (rd / "grade.txt").write_text(gout or ("PASS\n" if passed else ""), encoding="utf-8")
        for name in ("transcript.md", "grade.txt", "stdout.txt", "stderr.txt"):
            p = rd / name
            if p.exists():
                p.write_text(scrub(p.read_text(errors="replace")), encoding="utf-8")

        usage_value["cost"] = round(usage_value["cost"], 6)
        cumulative = round(previous_cost + usage_value["cost"], 6)
        result = dict(
            model=job["model"], display_name=job["display_name"], task=job["task"], repeat=job["repeat"],
            passed=bool(passed), status=status, exit_code=rc, wall_seconds=round(wall, 1),
            bundle_setting=h["prompt_bundle"] or "default", **usage_value, cumulative_cost=cumulative,
            attempt=len(attempts) + 1, fingerprint=job["fingerprint"],
            **analyze_transcript(transcript), final_message=scrub(final_message),
            stderr_tail=scrub(stderr_text)[-800:], grade_tail=scrub(gout)[-800:])
        if error:
            result["error"] = error

        with self.lock:
            attempts.append({"attempt": len(attempts) + 1, "status": status, "cost": usage_value["cost"]})
            atomic_json(attempts_path, attempts)
            atomic_json(rd / "result.json", result)
            tmp_line = rd / ".result.jsonl.tmp"
            tmp_line.write_text(json.dumps(result, ensure_ascii=False) + "\n", encoding="utf-8")
            os.replace(tmp_line, rd / "result.jsonl")
            self.active.pop(key, None)
            self.spent += usage_value["cost"]
            self.results[key] = result
            with open(self.out / "results.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(result, ensure_ascii=False) + "\n")
            self.done += 1
            width = len(str(self.total_jobs))
            print(f"[{self.done:>{width}}/{self.total_jobs}] {'PASS' if passed else 'FAIL'}  "
                  f"{job['display_name']}  {job['task']}  #{job['repeat']}  "
                  f"{status}  {wall:.1f}s  $" + format(usage_value['cost'], '.4f'), flush=True)
            if error:
                print("    " + error, flush=True)
        return result

    def run(self, pending, finished):
        self.out.mkdir(parents=True, exist_ok=True)
        with open(self.out / ".lock", "a+") as lockfile:
            try:
                fcntl.flock(lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("another runner is already using this output directory")
            try:
                # Recompute under the lock in case another process finished in the meantime.
                pending, finished = plan(self.cfg)
                self.previous_state()
                saved_cfg = json.loads(json.dumps(self.cfg))
                saved_cfg.pop("config_file", None)
                saved_cfg["output"]["directory"] = (
                    str(self.out.relative_to(ROOT)) if inside(self.out, ROOT) else "<external output>")
                atomic_json(self.out / "config.json", saved_cfg)
                self.total_jobs = len(pending)
                workers = min(self.cfg["execution"]["concurrency"], max(1, len(pending)))
                print(f"{len(pending)} jobs to run, {len(finished)} already finished; "
                      f"{workers} parallel workers.", flush=True)

                old_handlers = {}
                def interrupt(signum, frame):
                    if not self.stop.is_set():
                        print("\nStopping running jobs; rerun the same command to resume.", flush=True)
                    self.stop.set()
                for sig in (signal.SIGINT, signal.SIGTERM):
                    old_handlers[sig] = signal.signal(sig, interrupt)
                try:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                        # Keep a running window of jobs so cancellation does not queue thousands of tasks.
                        iterator = iter(pending)
                        running = set()

                        def fill():
                            while len(running) < workers and not self.stop.is_set() and not self.check_budget():
                                job = next(iterator, None)
                                if job is None:
                                    break
                                running.add(pool.submit(self.execute, job))
                                print(f"start  {job['display_name']}  {job['task']}  #{job['repeat']}", flush=True)

                        fill()
                        failures = []
                        while running:
                            done, running = concurrent.futures.wait(
                                running, timeout=0.5, return_when=concurrent.futures.FIRST_COMPLETED)
                            for future in done:
                                try:
                                    future.result()
                                except Exception as e:
                                    failures.append(e)
                                    self.stop.set()
                            fill()
                        if failures:
                            raise failures[0]
                finally:
                    for sig, handler in old_handlers.items():
                        signal.signal(sig, handler)
                    self.write_aggregate()

                if self.budget_hit.is_set():
                    print("Total cost cap reached ($%.4f). Increase limits.total_usd to continue." % self.spent)
                print("Finished %d/%d new jobs. Recorded spend: $%.4f." % (self.done, len(pending), self.spent))
                return 130 if self.stop.is_set() else (3 if self.budget_hit.is_set() else 0)
            finally:
                fcntl.flock(lockfile, fcntl.LOCK_UN)


def prerequisites(cfg):
    errors = []
    if os.name != "posix":
        errors.append("the runner requires Linux or macOS")
    if not shutil.which("bash"):
        errors.append("bash was not found")
    if not find_executable(cfg["harness"]["command"]):
        errors.append("harness executable not found: " + cfg["harness"]["command"][0])
    check = subprocess.run([python_executable(), "-c", "import pytest"], capture_output=True)
    if check.returncode:
        errors.append("pytest is not installed; run: python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt")
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="config.toml", help="TOML configuration file (default: config.toml)")
    ap.add_argument("--dry-run", action="store_true", help="validate the configuration and print jobs without running models")
    args = ap.parse_args(argv)
    try:
        cfg = load_config(args.config)
        pending, finished = plan(cfg)
        errors = prerequisites(cfg)
        has_key = bool(os.environ.get("OPENROUTER_API_KEY"))
        out = Path(cfg["output"]["directory"])
        shown = str(out.relative_to(ROOT)) if inside(out, ROOT) else str(out)
        if args.dry_run:
            print("Dry run: no model calls.")
            print(f"Models: {len(cfg['models'])} | Tasks: {len(cfg['selected_tasks'])} | "
                  f"Repeats: {cfg['tasks']['repeats']} | Jobs: {len(pending) + len(finished)}")
            print(f"Pending: {len(pending)} | Already finished: {len(finished)} | "
                  f"Concurrency: {cfg['execution']['concurrency']}")
            print(f"Harness: {cfg['harness']['adapter']} | Bundle: {cfg['harness']['prompt_bundle']} | "
                  f"Timeout: {cfg['execution']['timeout_seconds']}s")
            print("Limits: $%.2f per run | $%.2f total | Output: %s" % (
                cfg['limits']['per_run_usd'], cfg['limits']['total_usd'], shown))
            for task in cfg["selected_tasks"]:
                print("  task  " + task)
            for m in cfg["models"]:
                label = "  (" + m["display_name"] + ")" if m["display_name"] != m["slug"] else ""
                print("  model " + m["slug"] + label)
            if not has_key:
                print("Note: OPENROUTER_API_KEY is not set; set it before an actual run.")
            for e in errors:
                print("Error: " + e)
            if errors:
                return 2
            print("Configuration and tasks are valid.")
            return 0

        if pending:
            if not has_key:
                errors.append("set OPENROUTER_API_KEY before running the experiment")
            if errors:
                raise ValueError("\n".join(errors))
        if cfg["harness"]["adapter"] == "generic":
            print("Note: generic harnesses do not report Ori usage; cost limits require Ori usage data.", flush=True)
        experiment = Experiment(cfg)
        code = experiment.run(pending, finished)
        from leaderboard import generate
        results_path = out / "results.jsonl"
        if results_path.exists():
            results = read_results(results_path)
            if results:
                print()
                generate(results, out, use_rich=cfg["leaderboard"]["rich"],
                         show_per_task=cfg["leaderboard"]["show_per_task"], config=cfg)
        if any(r.get("status") == "runner_error" for r in experiment.results.values()):
            return code or 1
        return code
    except (OSError, ValueError, SyntaxError, tomllib.TOMLDecodeError) as e:
        print("Error: " + str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
