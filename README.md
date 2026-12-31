# Old models in a modern harness

This experiment was inspired by [@jjacky's post](https://x.com/jjacky/status/2138718944500625548) about trying "a modern day agent harness used on an old model". On December 31, 2026, I ran GPT-4o (May 2024), GPT-4o mini (July 2024), Llama 3.1 8B, and Claude Sonnet 5.6 on the same nine small Python coding tasks. All four were served by [OpenRouter](https://openrouter.ai) through OpenRouter's [Ori Code](https://openrouter.ai/docs/guides/ori/overview) harness.

The goal was to see how older models behave when given a modern agent's tools. Every run has a saved transcript, so you can read what the models actually did.

## Results

| Model | Passed | Cost | Tool calls | Notes |
| --- | ---: | ---: | ---: | --- |
| `anthropic/claude-sonnet-5.6` | 8/9 | $0.22 | 19 | The one failure was due to an unstated whitespace requirement in a hidden test |
| `openai/gpt-4o-2024-05-13` | 2/9 | $3.24 | 101 | Stopped by the cost cap on task 09 |
| `openai/gpt-4o-mini-2024-07-18` | 1/9 | $4.70 | 1,303 | Three timeouts |
| `meta-llama/llama-3.1-8b-instruct` | 0/9 | $0.0136 | 49 | Stopped after a few turns on most tasks |

Sonnet 5.6 passed every task except [task 09](runs/anthropic__claude-sonnet-5.6/09_bug_multifile_pipeline/result.json). Both GPT-4o models passed task 01, and GPT-4o also passed task 06.

The 36 main runs cost $8.18 in total. Costs come from [results.json](results.json) and exclude the pilot runs below. See [LEADERBOARD.md](LEADERBOARD.md) for per-task results and timing, or open [leaderboard.html](leaderboard.html) in a browser for a sortable, filterable version.

## Weird behavior

### Tool calls worked, but many file edits broke the code

GPT-4o and GPT-4o mini were able to call the bash tool. The problem came when they tried to write code. They repeatedly wrote the two characters `\n` into Python files instead of actual line breaks. On [task 07](runs/openai__gpt-4o-mini-2024-07-18/07_fix_bug_lru/transcript.md), GPT-4o mini ran:

```bash
echo "from collections import OrderedDict\n\n\nclass LRUCache:\n    ..." > lru.py
```

Shell `echo` without `-e` keeps those backslashes, and the next test run failed with `SyntaxError`. GPT-4o mini went on to make 249 bash calls on that task before the conversation exceeded its context window. Five of its eight failed tasks ended with a file that still contained these literal escape sequences.

GPT-4o looped on the same kind of problem in [task 09](runs/openai__gpt-4o-2024-05-13/09_bug_multifile_pipeline/transcript.md). Early on it wrote:

> It appears I mistakenly repeated a syntax error. Let me correct it and remove any previous faults in the `stats.py`.

Its explanations became less coherent as the run continued. After 59 model calls (62 bash calls), the runner stopped it at $2.75. The file still had a syntax error.

> The recurring issues continue clearly pointing subtly multiline strings breaking on returns through literals [...]

### GPT-4o mini repeated itself until the timeout

On [task 05](runs/openai__gpt-4o-mini-2024-07-18/05_multifile_discount/transcript.md), GPT-4o mini made 409 bash calls in 15 minutes, 167 of which failed, and spent $1.53. Most of those calls were repeats: it ran `python3 -m pytest -q` 153 times and ran the same command to rewrite `shop/cart.py` 121 times. The run timed out without a final answer, and [`shop/pricing.py`](runs/openai__gpt-4o-mini-2024-07-18/05_multifile_discount/grade.txt) still contained:

```text
PERCENT_DISCOUNTS = {"SAVE10": 10, "HALF": 50}\n\n
```

### Models said they were done when they weren't

On [task 02](runs/openai__gpt-4o-mini-2024-07-18/02_implement_roman/transcript.md), GPT-4o mini made a single bash call and reported creating `roman.py` with both requested functions. The file was one long line full of literal `\n` sequences.

On [task 04](runs/meta-llama__llama-3.1-8b-instruct/04_refactor_report/result.json), Llama described moving the report code into three new files, `data_reader.py`, `region_parser.py`, and `total_formatter.py`, and added: "The `pytest` command still passes, indicating that the refactored code does not introduce any new bugs or changes in behavior." The hidden test found that the function had not been split into helpers.

### Llama printed tool calls as text and stopped

Llama 3.1 8B didn't get stuck in long loops. It usually stopped after a few turns (1 to 7 on eight of the nine tasks, 21 on task 05). On [task 02](runs/meta-llama__llama-3.1-8b-instruct/02_implement_roman/transcript.md), its final answer talked about editing an existing file:

> I will make sure to edit the existing `roman.py` file instead of creating a new one. Here is the corrected code:

> `<function=bash>{"command":"python roman.py","timeout_s":10}</function>`

That tool call was never executed, and `roman.py` did not exist when the task was graded. On [task 08](runs/meta-llama__llama-3.1-8b-instruct/08_implement_duration/transcript.md), Llama made no tool calls at all and wrote shell-command fragments directly into its response.

### With the default tools, GPT-4o looked for help

Before the main experiment, all four models attempted task 01 with Ori's default prompt bundle. In that [pilot](pilot_default/runs/openai__gpt-4o-2024-05-13/01_fix_bug_intervals/transcript.md), GPT-4o never used the edit tool. It searched the web four times, changed the working directory ten times, and sent four messages to a nonexistent agent named `edit_file`:

```text
collaboration__followup_task (failed)
target: edit_file
message: Add implementation for merging intervals in intervals.py.
output (failed) after 7ms: live agent path `/root/edit_file` not found
```

After spending $1.78, it concluded: "I have successfully implemented the fix in the `intervals.py` file." In the [same pilot](pilot_default/runs/openai__gpt-4o-mini-2024-07-18/01_fix_bug_intervals/transcript.md), GPT-4o mini called the sleep tool 144 times, for one second each time.

That first pilot's runner crashed when saving results, so only its transcripts and an [error record](pilot_default/results_partial.json) remain. A [second pilot](pilot_freehand/results.json) on the same task used the bash-only bundle: Sonnet 5.6 and both GPT-4o models passed, and Llama 3.1 8B failed.

## How it works

The main experiment used Ori Code 0.20.5 on Linux with `ori code exec` and `ORI_PROMPT_BUNDLE=freehand`. That bundle gives every model one tool, bash, which it uses to read files, edit files, and run tests.

1. For each model and task, the runner makes a fresh copy of `tasks/<task>/` in a temporary directory outside this repository.
2. It sends the contents of `TASK.md`, plus a short instruction to work inside that directory, to the harness.
3. When the harness exits, `grade.py` applies the tests in `hidden/<task>/`. Those tests and the reference solutions are not copied into the model's working directory.
4. `leaderboard.py` writes the results to the terminal, Markdown, and HTML.

The original runs had a 15-minute timeout and a $2.50 cost cap per run, with four runs in parallel. The original runner checked costs every five seconds; the current one checks every two seconds by default. A run can exceed its cap before it is stopped: GPT-4o's task 09 run reached $2.75.

| Task | Description |
| --- | --- |
| [01_fix_bug_intervals](tasks/01_fix_bug_intervals/TASK.md) | Fix merging of touching intervals |
| [02_implement_roman](tasks/02_implement_roman/TASK.md) | Convert between integers and Roman numerals |
| [03_cli_flag_csv](tasks/03_cli_flag_csv/TASK.md) | Add a `--json` flag to a CSV command-line tool |
| [04_refactor_report](tasks/04_refactor_report/TASK.md) | Split a sales report function into helpers |
| [05_multifile_discount](tasks/05_multifile_discount/TASK.md) | Add percentage discount codes across several files |
| [06_read_then_edit_config](tasks/06_read_then_edit_config/TASK.md) | Add an EU region using rules from local docs |
| [07_fix_bug_lru](tasks/07_fix_bug_lru/TASK.md) | Fix an LRU cache eviction bug |
| [08_implement_duration](tasks/08_implement_duration/TASK.md) | Parse durations such as `1h30m` |
| [09_bug_multifile_pipeline](tasks/09_bug_multifile_pipeline/TASK.md) | Fix client totals in a log pipeline |

## Quickstart

You need Linux or macOS, Python 3.11 or later, bash, git, and an OpenRouter API key for paid runs. `pkill` is also used to clean up Ori processes.

```bash
git clone https://github.com/colesmcintosh/old-models-modern-harness.git
cd old-models-modern-harness
python3 experiment.py setup
```

`python3 experiment.py setup` (or `make setup`) creates `.venv` and installs [requirements.txt](requirements.txt). You can view the published results and check the grader right away, without an API key:

```bash
.venv/bin/python leaderboard.py --input results.json --output .
python3 experiment.py test
```

To run models, install Ori and set your key:

```bash
curl -fsSL https://openrouter.ai/labs/ori/install.sh | bash
export PATH="$HOME/.local/bin:$PATH"
read -r -s -p "OpenRouter API key: " OPENROUTER_API_KEY
echo
export OPENROUTER_API_KEY
```

Then edit [`config.toml`](config.toml) to choose models, tasks, repeats, concurrency, and spending limits. Add any number of `[[models]]` entries. For example, to run only the first three tasks:

```toml
[tasks]
select = ["01_fix_bug_intervals", "02_implement_roman", "03_cli_flag_csv"]
repeats = 1
```

Check the configuration with a dry run, then start the experiment:

```bash
.venv/bin/python run.py --config config.toml --dry-run   # no model calls
.venv/bin/python run.py --config config.toml             # paid OpenRouter requests
.venv/bin/python leaderboard.py --config config.toml     # regenerate leaderboard
```

With GNU Make, the equivalent shortcuts are `make dry-run`, `make run`, and `make leaderboard`. `make leaderboard` without arguments prints the latest experiment if one exists, otherwise the published results. `make published-leaderboard` always regenerates the published results.

Dry runs still check that Ori is installed, but they don't need an API key. The default config uses the same four models and nine tasks, with a $2.50 cap per run and an $18.50 total cap. New results go to `outputs/experiment/`, which is ignored by git, so the published results stay unchanged. Rerunning the same command resumes the experiment and skips finished jobs. Use a different `output.directory` for a fresh experiment.

To grade a new run manually:

```bash
.venv/bin/python grade.py 01_fix_bug_intervals outputs/experiment/runs/anthropic__claude-sonnet-5.6/01_fix_bug_intervals/run-1/work
```

See [AGENTS.md](AGENTS.md) for every configuration option, resuming rules, exit codes, and instructions for adding tasks, models, or another harness.

## Repository layout

```text
tasks/<task>/                     Prompts and starting files given to the model
hidden/<task>/                    Tests applied after each run
reference/<task>/                 Reference solutions for checking the grader
config.toml                       Experiment configuration
config.example.toml               Unchanged default configuration
run.py                            Parallel, resumable runner
grade.py                          Runs the hidden tests
leaderboard.py                    Generates terminal, Markdown, and HTML leaderboards
experiment.py, Makefile           Setup, dry-run, run, leaderboard, and test commands
results.json                      Summary of the 36 published main runs
runs/<model>/<task>/              transcript.md, grade.txt, and result.json per main run
LEADERBOARD.md, leaderboard.html  Leaderboard for the published main runs
pilot_default/, pilot_freehand/   Two pilots on task 01
models.json                       Snapshot of the four models and their OpenRouter pricing
runner.py                         Alternative command-line entry point for run.py
```

Published transcripts have local paths replaced with placeholders such as `<workdir>`, and internal session identifiers removed.

## Caveats

- Each model ran each of these nine custom tasks once. This is an informal experiment, not a standard benchmark, and results can vary between attempts.
- Every model in the main experiment had only bash. Results may differ with dedicated file-reading and file-editing tools.
- The recorded runs placed working copies under the experiment's `runs/` directory, without hidden tests. The current runner uses a temporary directory. Neither is an operating-system sandbox: models execute shell commands on your machine, so use a container or VM if you need isolation.
- Sonnet 5.6 failed task 09 because one hidden test line contained two consecutive spaces inside a client name, which the task did not mention. With a single space between the same words, its solution passes. The published score keeps the recorded failure, and the hidden test is unchanged.
- Model availability and prices on OpenRouter change over time.

## License

[MIT](LICENSE)
