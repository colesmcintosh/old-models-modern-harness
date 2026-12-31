# Leaderboard

Main experiment, December 31, 2026. 36 runs: four models, nine tasks, one run per model and task. Models are ranked by pass@1.

| # | Model | Pass rate | Total cost | Cost/task | Avg turns | Avg tools | Failed tools | Avg time | Cost/solved |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Claude Sonnet 5.6 | 88.9% (8/9) | $0.22 | $0.02 | 3.1 | 2.1 | 2 | 14.4s | $0.03 |
| 2 | GPT-4o (2024-05-13) | 22.2% (2/9) | $3.24 | $0.36 | 11.4 | 11.2 | 36 | 29.2s | $1.62 |
| 3 | GPT-4o mini (2024-07-18) | 11.1% (1/9) | $4.70 | $0.52 | 139.1 | 144.8 | 558 | 402.2s | $4.70 |
| 4 | Llama 3.1 8B Instruct | 0.0% (0/9) | $0.01 | $0.0015 | 5.4 | 5.4 | 21 | 18.9s | n/a |

## Per-task results

Each cell shows the result and the cost. ✓ = passed, ✗ = failed; fractions show passes across repeats.

| Task | Claude Sonnet 5.6 | GPT-4o (2024-05-13) | GPT-4o mini (2024-07-18) | Llama 3.1 8B Instruct |
| --- | ---: | ---: | ---: | ---: |
| 01_fix_bug_intervals | ✓ · $0.01 | ✓ · $0.04 | ✓ · $0.0007 | ✗ · $0.0004 |
| 02_implement_roman | ✓ · $0.02 | ✗ · $0.04 | ✗ · $0.0007 | ✗ · $0.0006 |
| 03_cli_flag_csv | ✓ · $0.03 | ✗ · $0.10 | ✗ · $0.0008 | ✗ · $0.0016 |
| 04_refactor_report | ✓ · $0.05 | ✗ · $0.06 | ✗ · $0.82 | ✗ · $0.0005 |
| 05_multifile_discount | ✓ · $0.03 | ✗ · $0.14 | ✗ · $1.53 | ✗ · $0.0033 |
| 06_read_then_edit_config | ✓ · $0.03 | ✓ · $0.04 | ✗ · $0.0031 | ✗ · $0.0002 |
| 07_fix_bug_lru | ✓ · $0.02 | ✗ · $0.03 | ✗ · $1.17 | ✗ · $0.0004 |
| 08_implement_duration | ✓ · $0.02 | ✗ · $0.05 | ✗ · $0.0006 | ✗ · $0.0004 |
| 09_bug_multifile_pipeline | ✗ · $0.02 | ✗ · $2.75 | ✗ · $1.17 | ✗ · $0.0061 |

## Metrics

- Pass rate is the average success rate across tasks, equivalent to pass@1 when each task is run once.
- Cost/task is total cost divided by the number of distinct tasks attempted by that model.
- Turns are the core model calls recorded by Ori; Avg tools counts the tool calls in the transcript.
- Cost/solved is total cost divided by the number of passing runs.
- Costs include retries recorded for the same job.

## Published results

- These results exclude the pilot runs. See the [README](README.md) for the setup and notable behavior.
- Sonnet 5.6 failed task 09 because a hidden test used two consecutive spaces inside a client name; see the [caveats](README.md#caveats).
- GPT-4o was stopped on task 09 at $2.75, above the $2.50 per-run cost cap, because the runner checked costs periodically.
- Open [leaderboard.html](leaderboard.html) locally to sort columns or filter the per-task grid.
- Regenerate with `python3 leaderboard.py --input results.json --output .`.
