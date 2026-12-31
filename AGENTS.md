# Instructions for coding agents

This repository runs coding tasks through OpenRouter with Ori Code and grades each result with hidden tests. See [README.md](README.md) for the original experiment and its results. Run all commands below from the repository root. Do not put the contents of `hidden/` or `reference/` into a model's prompt or working directory.

## 1. Prerequisites

- Linux or macOS (the runner uses Unix process groups; the original experiment ran on Linux).
- Python 3.11 or later, with `venv` and `pip`.
- bash, curl, git, and `pkill` (part of procps on Linux).
- An OpenRouter API key for actual model runs. Dry runs, grading, and leaderboard generation do not need one.

Check the basic tools:

```bash
python3 --version
bash --version
git --version
```

## 2. Clone and install

```bash
git clone https://github.com/colesmcintosh/old-models-modern-harness.git
cd old-models-modern-harness
python3 experiment.py setup
curl -fsSL https://openrouter.ai/labs/ori/install.sh | bash
export PATH="$HOME/.local/bin:$PATH"
ori --version
```

`python3 experiment.py setup` creates `.venv` and installs `requirements.txt`. The only required package is pytest. `rich` is optional; if it is installed in `.venv`, the leaderboard uses it for terminal output.

## 3. Set the API key

If the key is already available in your environment, leave it there. Otherwise, enter it without putting the key itself in a command, file, or conversation:

```bash
read -r -s -p "OpenRouter API key: " OPENROUTER_API_KEY
echo
export OPENROUTER_API_KEY
```

Check only that it is set:

```bash
test -n "$OPENROUTER_API_KEY" && echo "OPENROUTER_API_KEY is set"
```

## 4. Edit the configuration

`config.toml` is the default configuration, and `config.example.toml` stores an unchanged copy of the defaults. Edit `config.toml`. To restore the defaults:

```bash
cp config.example.toml config.toml
```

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

## 5. Validate and run

Validate without making model calls:

```bash
python3 experiment.py dry-run --config config.toml
```

Direct equivalent (also `make dry-run`):

```bash
.venv/bin/python run.py --config config.toml --dry-run
```

A dry run checks that Ori is installed, but does not require an API key.

Check the grader with the reference solutions, also without model calls:

```bash
python3 experiment.py test
```

Run the experiment. This makes paid OpenRouter requests:

```bash
python3 experiment.py run --config config.toml
```

Or directly:

```bash
.venv/bin/python run.py --config config.toml
```

The runner creates one job for every model, task, and repeat. Each job gets a separate temporary copy of only its task directory, outside this repository. Hidden tests run after the harness exits.

Rerun the same command to resume. Finished jobs are skipped, including tasks that failed grading, timed out, or reached the per-run cost cap. Jobs stopped by an interruption, a runner error, or the total cost cap are retried. If you change the harness or task files, choose a new `output.directory`; the runner refuses to mix those results. Use a new output directory for any completely new experiment.

Cost checks are periodic (`execution.poll_seconds`, default 2), so parallel runs can slightly exceed a spending cap. Increase `limits.total_usd` to continue after reaching the total cap.

Exit codes: `0` means the requested jobs finished (individual tasks may still have failed grading), `1` means a runner error, `2` means invalid configuration or missing prerequisites, `3` means the total cost cap was reached, and `130` means interrupted.

Makefile equivalents are `make setup`, `make dry-run`, `make run`, `make leaderboard`, and `make test`. Pass `CONFIG=path/to/config.toml` to change the config used by `make dry-run` or `make run`. GNU Make is not required.

## 6. Read the results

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

The runner prints the leaderboard when it finishes. Regenerate it without model calls:

```bash
.venv/bin/python leaderboard.py --config config.toml
```

Regenerate the published December 31, 2026 results with the following command, or with `make published-leaderboard`:

```bash
.venv/bin/python leaderboard.py --input results.json --output .
```

Without arguments, `python3 leaderboard.py` or `make leaderboard` uses the configured output directory if it contains results, and otherwise uses the published `results.json`. Add `--no-rich` to force the standard-library renderer.

Models are ranked by pass rate, with lower total cost breaking ties. Pass rate is averaged across tasks; with one run per task it is pass@1. Cost/task is total cost divided by the number of distinct tasks. Cost/solved is total cost divided by the number of passing runs, or `n/a` if none passed. Turns are core model calls recorded by Ori. Open `leaderboard.html` in a browser to sort columns or filter the per-task grid.

## 7. Add a task

Create a task directory and a matching hidden-test directory with the same name:

```bash
tasks/10_add_numbers/
  TASK.md
  calc.py
hidden/10_add_numbers/
  test_hidden.py
reference/10_add_numbers/              Optional reference solution
  calc.py
```

Example:

```bash
mkdir -p tasks/10_add_numbers hidden/10_add_numbers reference/10_add_numbers

cat > tasks/10_add_numbers/TASK.md <<'EOF'
# Task: add numbers

Implement add(a, b) in calc.py so that it returns the sum of a and b.
EOF

cat > tasks/10_add_numbers/calc.py <<'EOF'
def add(a, b):
    raise NotImplementedError
EOF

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
python3 experiment.py dry-run --config config.toml
.venv/bin/python grade.py --reference 10_add_numbers
```

With `select = "all"`, the next run includes the new task.

## 8. Add a model

Add another table to `config.toml`, together with the existing model entries. `display_name` is optional.

```toml
[[models]]
slug = "provider/model-name"
display_name = "Readable model name"
```

Use an OpenRouter model slug that supports tool calling. You can list available slugs without making a model request:

```bash
python3 - <<'PY'
import json
import urllib.request

with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=30) as response:
    models = json.load(response)["data"]
for model in models:
    if "tools" in model.get("supported_parameters", []):
        print(model["id"])
PY
```

Then validate:

```bash
python3 experiment.py dry-run --config config.toml
```

If you use the same output directory, the existing jobs are skipped and only the new model's jobs run. The previous spend still counts toward `limits.total_usd`.
