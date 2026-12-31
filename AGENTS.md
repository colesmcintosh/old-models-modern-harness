# Instructions for coding agents

This repository runs coding tasks through OpenRouter with Ori Code and grades each result with hidden tests. See [README.md](README.md) for the original experiment and its results. Run all commands below from the repository root. Do not put the contents of `hidden/` or `reference/` into a model's prompt or working directory.

## 1. Setup

Requires Linux or macOS (the runner uses Unix process groups), Python 3.11 or later with `venv` and `pip`, bash, curl, git, and `pkill` (part of procps on Linux).

```bash
git clone https://github.com/colesmcintosh/old-models-modern-harness.git
cd old-models-modern-harness
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
curl -fsSL https://openrouter.ai/labs/ori/install.sh | bash
export PATH="$HOME/.local/bin:$PATH"
```

The only required Python package is pytest. The leaderboard also uses `rich` for terminal output if it is installed in `.venv`.

For actual model runs, set `OPENROUTER_API_KEY` in the environment if it isn't already set. Don't put the key itself in a command, file, or conversation.

```bash
read -r -s -p "OpenRouter API key: " OPENROUTER_API_KEY
echo
export OPENROUTER_API_KEY
```

Dry runs, grading, and leaderboard generation don't need an API key.

## 2. Edit the configuration

`config.toml` is the default configuration. Edit it directly, or copy it to another file and pass that file with `--config`. To discard local changes and restore the committed defaults, run `git restore config.toml`.

| Section | Settings |
| --- | --- |
| `[[models]]` | OpenRouter `slug` and optional `display_name` for each model |
| `[tasks]` | `select`: `"all"`, a glob such as `"0[1-3]_*"`, or a list of names and globs; `repeats`: runs per model and task |
| `[harness]` | `command`, `adapter`, `prompt_bundle`, `prompt_suffix`, and `[harness.env]` |
| `[execution]` | `concurrency`, `timeout_seconds`, `poll_seconds`, `grading_timeout_seconds` |
| `[limits]` | `per_run_usd` and `total_usd` |
| `[output]` | `directory` (default `outputs/experiment/`), `resume`, `retry_errors`, `keep_workdirs`, `keep_stores` |
| `[leaderboard]` | `rich` and `show_per_task` |

The default harness runs `ori code exec` with `ORI_PROMPT_BUNDLE=freehand`. Set `prompt_bundle = "default"` to use Ori's default bundle. A custom harness can set `adapter = "generic"` and provide a `command` array using `{model}`, `{workdir}`, `{store}`, `{prompt}`, `{prompt_file}`, or `{transcript}`. Generic harnesses do not report Ori usage, so their cost limits cannot be enforced.

Unknown configuration keys are treated as errors. Relative paths in the configuration are resolved from the repository root.

## 3. Validate and run

```bash
.venv/bin/python run.py --config config.toml --dry-run   # no model calls
.venv/bin/python grade.py --reference                   # check the grader, no model calls
.venv/bin/python run.py --config config.toml             # paid OpenRouter requests
```

A dry run checks that Ori is installed but doesn't require an API key.

The runner creates one job for every model, task, and repeat. Each job gets a separate temporary copy of only its task directory, outside this repository. Hidden tests run after the harness exits.

Rerun the same command to resume. Finished jobs are skipped, including tasks that failed grading, timed out, or reached the per-run cost cap. Jobs stopped by an interruption, a runner error, or the total cost cap are retried. Set `output.retry_errors = false` to avoid retrying runner errors. Setting `output.resume = false` makes the runner fail if a selected job already has output.

If you change the harness or task files, choose a new `output.directory`; the runner refuses to mix those results. Also use a new output directory for a completely new experiment.

Cost checks are periodic (`execution.poll_seconds`, default 2), so runs can exceed a spending cap. Increase `limits.total_usd` to continue after reaching the total cap.

Exit codes: `0` means the requested jobs finished (individual tasks may still have failed grading), `1` means a runner error, `2` means invalid configuration or missing prerequisites, `3` means the total cost cap was reached, and `130` means interrupted.

## 4. Read the results

With the default output directory:

```text
outputs/experiment/
  config.json
  results.jsonl                         One latest result per job after the experiment ends
  LEADERBOARD.md
  leaderboard.html
  runs/<model>/<task>/run-<n>/
    result.json
    result.jsonl                        Result for this individual job
    attempts.json
    transcript.md
    grade.txt
    work/                               Final files, if keep_workdirs is true
```

The runner prints the leaderboard when it finishes. To regenerate it:

```bash
.venv/bin/python leaderboard.py --config config.toml
.venv/bin/python leaderboard.py --input results.json --output .   # published results
```

Without arguments, `leaderboard.py` uses the configured output directory if it contains results, and otherwise uses the published `results.json`. Add `--no-rich` to force the standard-library renderer. Metric definitions are in the generated `LEADERBOARD.md`; ties in pass rate are broken by lower total cost.

To grade a run manually:

```bash
.venv/bin/python grade.py 01_fix_bug_intervals outputs/experiment/runs/anthropic__claude-sonnet-5.6/01_fix_bug_intervals/run-1/work
```

## 5. Add a task

Create a task directory and a matching hidden-test directory with the same name. For example:

```bash
mkdir -p tasks/10_add_numbers hidden/10_add_numbers reference/10_add_numbers

cat > tasks/10_add_numbers/TASK.md <<'EOF'
# Task: add numbers

Implement add(a, b) in calc.py so that it returns the sum of a and b.
EOF

echo 'def add(a, b): raise NotImplementedError' > tasks/10_add_numbers/calc.py

cat > hidden/10_add_numbers/test_hidden.py <<'EOF'
from calc import add


def test_add():
    assert add(2, 3) == 5
    assert add(-1, 1) == 0
EOF

cat > reference/10_add_numbers/calc.py <<'EOF'
def add(a, b):
    return a + b
EOF
```

The reference solution is optional.

Hidden-test contract:

- Place exactly one grader in `hidden/<task>/`.
- `test_hidden.py` is a pytest file. After the run, the grader copies the finished working directory to a temporary directory, copies `test_hidden.py` into its root, and runs `python -m pytest -q -p no:cacheprovider test_hidden.py` there.
- Alternatively, `grade.sh` runs as `bash hidden/<task>/grade.sh <workdir>`, with `<workdir>` as the current directory.
- Alternatively, `grade.py` runs as `python hidden/<task>/grade.py <workdir> <original-task-directory>`. The existing `06_read_then_edit_config` task instead receives the path to its original `config/services.json` as the second argument.
- Exit code `0` means pass; any other exit code means fail.
- Reference files are overlaid on a fresh copy of the task, so a reference directory only needs the changed files.
- Task names must use letters, digits, `_`, `-`, or `.` and start with a letter or digit. Do not use symlinks in task files.

Validate and grade the new task:

```bash
.venv/bin/python run.py --config config.toml --dry-run
.venv/bin/python grade.py --reference 10_add_numbers
```

With `select = "all"`, the next run includes the new task.

## 6. Add a model

Add another table to `config.toml`, together with the existing model entries. `display_name` is optional.

```toml
[[models]]
slug = "provider/model-name"
display_name = "Readable model name"
```

Use an OpenRouter model slug that supports tool calling. List the available models without making a model request:

```bash
curl -fsSL https://openrouter.ai/api/v1/models | python3 -c 'import json, sys
for m in json.load(sys.stdin)["data"]:
    if "tools" in m.get("supported_parameters", []):
        print(m["id"])'
```

Then run `.venv/bin/python run.py --config config.toml --dry-run`. If you use the same output directory, existing jobs are skipped and only the new model's jobs run. Previous spend still counts toward `limits.total_usd`.
