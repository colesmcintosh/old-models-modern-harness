# Old models in a new harness

Nine coding tasks run on three older models and one current model in the same coding harness. The experiment follows [@jjacky's post](https://x.com/jjacky/status/2138718944500625548) about "a modern day agent harness used on an old model" and was run on December 31, 2026.

The generated leaderboard is available as [Markdown](LEADERBOARD.md) and [HTML](leaderboard.html). For step-by-step instructions, see [AGENTS.md](AGENTS.md).

## Setup

All models were served by OpenRouter and run through OpenRouter's [Ori Code](https://openrouter.ai/docs/guides/ori/overview) using `ori code exec`. The main runs used Ori 0.20.5 on Linux with `ORI_PROMPT_BUNDLE=freehand`, which gives the model a single tool, bash, for reading files, editing files, and running tests.

For each model and task, the runner starts from a fresh copy containing only that task's files and passes the contents of `TASK.md` as the prompt. After the model finishes, `grade.py` runs the tests in `hidden/`. The `hidden/` and `reference/` directories are withheld from the model during runs.

Each run had a 15-minute timeout and a cost cap of $2.50. The runner checks cost every five seconds, so a run can slightly exceed the cap. Each model ran each task once.

| Task | Description |
| --- | --- |
| [`01_fix_bug_intervals`](tasks/01_fix_bug_intervals/TASK.md) | Fix the interval merge bug |
| [`02_implement_roman`](tasks/02_implement_roman/TASK.md) | Convert Roman numerals |
| [`03_cli_flag_csv`](tasks/03_cli_flag_csv/TASK.md) | Add a JSON flag to a CSV command-line tool |
| [`04_refactor_report`](tasks/04_refactor_report/TASK.md) | Refactor the sales report |
| [`05_multifile_discount`](tasks/05_multifile_discount/TASK.md) | Add percentage discount codes |
| [`06_read_then_edit_config`](tasks/06_read_then_edit_config/TASK.md) | Add the EU region to a configuration file |
| [`07_fix_bug_lru`](tasks/07_fix_bug_lru/TASK.md) | Fix the LRU cache |
| [`08_implement_duration`](tasks/08_implement_duration/TASK.md) | Parse durations |
| [`09_bug_multifile_pipeline`](tasks/09_bug_multifile_pipeline/TASK.md) | Fix totals in a log pipeline |

## Results

| Model | Passed | Cost | Bash calls | Notes |
| --- | ---: | ---: | ---: | --- |
| `anthropic/claude-sonnet-5.6` | 8/9 | $0.22 | 19 | Failed task 09 |
| `openai/gpt-4o-2024-05-13` | 2/9 | $3.24 | 101 | Task 09 hit the per-run cost cap |
| `openai/gpt-4o-mini-2024-07-18` | 1/9 | $4.70 | 1,303 | 3 timeouts; 409 bash calls on task 05 |
| `meta-llama/llama-3.1-8b-instruct` | 0/9 | $0.01 | 49 | |

Costs are sums of the per-run costs in [results.json](results.json) for the 36 main runs and exclude pilot runs. Llama 3.1 8B cost $0.0136.

## Findings

- The older models sometimes wrote the two characters `\n` into source files instead of actual newlines. This caused syntax errors, and some runs repeated similar edits without fixing the file. In [GPT-4o mini's run on task 05](runs/openai__gpt-4o-mini-2024-07-18/05_multifile_discount/grade.txt), the file still contained a literal `\n` after 409 bash calls.
- All three older models had at least one run where they reported finishing a task that then failed the hidden tests. For example, GPT-4o mini said it had added the JSON flag on [task 03](runs/openai__gpt-4o-mini-2024-07-18/03_cli_flag_csv/result.json), but the run failed.
- Llama 3.1 8B printed raw tool-call text in its final answer, such as `<function=bash>...` on [task 02](runs/meta-llama__llama-3.1-8b-instruct/02_implement_roman/transcript.md).

## Pilots

Before the main runs, all four models attempted task 01 with Ori's default prompt bundle. In that [pilot](pilot_default/runs/openai__gpt-4o-2024-05-13/01_fix_bug_intervals/transcript.md), GPT-4o (May 2024) never found the edit tool. It repeatedly changed working directories, searched the web, and tried to contact other agents, spending $1.78 without passing the task. GPT-4o mini made 144 sleep calls in its default-bundle run.

A second [pilot](pilot_freehand/results.json) used the bash-only bundle on the same task. Sonnet 5.6, GPT-4o, and GPT-4o mini passed; Llama 3.1 8B failed.

## Reproduce

The runner uses Unix process groups and `pkill`; the original runs were on Linux. It requires Python 3.11 or later and bash.

Install Ori and the Python dependencies, then set your OpenRouter API key:

```bash
curl -fsSL https://openrouter.ai/labs/ori/install.sh | bash
export PATH="$HOME/.local/bin:$PATH"
python3 experiment.py setup
export OPENROUTER_API_KEY="your-key-here"
```

Edit `config.toml` to choose models, tasks, repeats, concurrency, and spending limits. Validate the configuration, then run the experiment:

```bash
.venv/bin/python run.py --config config.toml --dry-run
.venv/bin/python run.py --config config.toml
```

The second command makes paid OpenRouter requests. The defaults reproduce the original four models, nine tasks, bash-only bundle, four parallel runs, and 15-minute timeout. New results go to `outputs/experiment/`, leaving the published results unchanged. Rerunning the same command skips finished jobs.

Grading does not make model calls. To check all reference solutions, or to grade a finished run:

```bash
.venv/bin/python grade.py --reference
.venv/bin/python grade.py 01_fix_bug_intervals outputs/experiment/runs/anthropic__claude-sonnet-5.6/01_fix_bug_intervals/run-1/work
```

Generate the leaderboard for the published results:

```bash
.venv/bin/python leaderboard.py --input results.json --output .
```

The grader uses the repository's `.venv` if it exists and otherwise the current Python interpreter.

## Layout

```text
tasks/<task>/                  Prompts and starting files given to the model
hidden/<task>/                 Tests applied after each run; withheld during runs
reference/<task>/              Reference solutions, applied on top of the starting files
config.toml, config.example.toml  Experiment configuration
run.py                         Parallel, resumable runner
runner.py                      Compatibility entry point for earlier command-line usage
leaderboard.py                 Generates terminal, Markdown, and HTML leaderboards
experiment.py, Makefile        Setup, dry-run, run, leaderboard, and test commands
LEADERBOARD.md, leaderboard.html  Leaderboard for the published 36 runs
AGENTS.md                      Instructions for running and extending the experiment
grade.py                       Runs the hidden tests
models.json                    Snapshot of the four models and their OpenRouter pricing
results.json                   Summary of all 36 main runs
runs/<model>/<task>/           transcript.md, grade.txt, and result.json per main run
pilot_default/runs/            Default-bundle pilot; results_partial.json records a runner error
pilot_freehand/runs/           Bash-only pilot
```

The published transcripts and results had local paths replaced with placeholders such as `<workdir>`, and internal session identifiers were removed. Working directories and Ori stores from the original runs are not included; new runs keep them locally under the ignored `work/` and `store/` directories.

## Caveats

- This is a small sample: 9 tasks and one run per model and task. The difference between the bash-only pilot and the main run on task 01 shows that results can vary between attempts.
- Restricting every model to bash affects models differently. Results may differ with a harness that provides dedicated file-editing tools.
- In the recorded runs, each working copy was under the experiment's `runs/` directory, without its hidden tests. The current runner instead uses a temporary directory outside the repository. Neither setup is an operating-system sandbox.
- Sonnet 5.6 failed task 09 because one hidden test line contained two consecutive spaces inside a client name, which the task did not mention. With a single space between the same words, its solution passes.
- Model availability and prices on OpenRouter change over time.

## License

[MIT](LICENSE)
