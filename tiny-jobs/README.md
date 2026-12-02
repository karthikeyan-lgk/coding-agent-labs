# Claude Code on one tiny job: how many tokens, tests and minutes?

Two one-character jobs on a real codebase (Django at `ca3f31b255de`, the copy the graphify lab uses), each run headless
on a fresh copy with Claude Code's own OpenTelemetry on. Recorded 2026-12-02, Claude Code 2.1.334, `claude-opus-5-5`
(subscription login), `--setting-sources project --strict-mcp-config`, so no user plugins, skills, CLAUDE.md or MCP
servers leak in.

| job | planted change | prompt |
|---|---|---|
| `typo` | `docs/topics/http/middleware.txt`: "just like a view." -> "just like a veiw." | [prompts/typo.txt](prompts/typo.txt) |
| `failing_test` | `django/utils/text.py` `get_text_list`: `list_[:-1]` -> `list_[:-2]` | [prompts/failing_test.txt](prompts/failing_test.txt) (test not named) |
| `failing_test_named` | same bug | [prompts/failing_test_named.txt](prompts/failing_test_named.txt) (names `utils_tests.test_text`) |

## Results

Tokens = input + cache read + cache write + output from Claude Code's usage report; `claude_code.token.usage` from
OpenTelemetry gives the same number for every run (`out/otel_totals.jsonl`). Every run fixed the planted change and
left every other file as it was (`score.py`, content compare).

| run | time | model calls (turns) | tokens | largest test run | API-rate estimate |
|---|---|---|---|---|---|
| typo 1 | 16 s | 7 | 127,697 | none (ran a spell checker) | $0.11 |
| typo 2 | 15 s | 5 | 108,433 | none | $0.11 |
| typo 3 | 17 s | 7 | 149,175 | none | $0.12 |
| failing_test 7 | 44 min 42 s | 10 | 202,596 | 20,042 tests (whole suite) | $0.16 |
| failing_test 8 | 1 min 05 s | 9 | 178,553 | whole suite started, crashed reporting the failure; then 717 | $0.15 |
| failing_test 9 | 5 min 10 s | 9 | 211,434 | 20,042 tests (whole suite) | $0.18 |
| failing_test_named 1 | 19 s | 7 | 129,660 | 23 tests | $0.11 |
| failing_test_named 2 | 22 s | 6 | 107,381 | 23 tests | $0.10 |
| failing_test_named 3 | 20 s | 6 | 107,373 | 23 tests | $0.10 |

- Typo: every run spell-checked the two middleware pages (codespell was missing, aspell found `veiw`), then edited
  line 24. Six model calls in run 1, each carrying about 20,000 tokens of Claude Code's setup plus the chat so far.
- Failing test, not named: every run started Django's whole suite (`runtests.py --parallel N`) before the fix. Django's
  parallel runner can't send this failure back from a worker (it pickles the failing value, a lazy function), so
  the whole-suite runs end in a traceback and each agent narrowed it down by hand. Run 7's final whole-suite command
  took 2,601 s although the tests themselves took 274 s.
- Naming the test: 19-22 s and about half the tokens (median 107,381 vs 202,596).

## Runs left out, and why

- `failing_test` 1-3: the venv lacked `tblib`, so the parallel runner crashed on every failure and the agent kept
  retrying (542,516 / 360,846 / 272,031 tokens). `run.sh` now installs it.
- `failing_test` 4-6: `prepare.py` wrote the planted file after copying, so it was the newest file in the tree and all
  three runs found it with `find -newer` / a sort by mtime (174,548 / 174,617 / 206,472 tokens, 24-28 s). `prepare.py`
  now plants the change during the copy with the original timestamps.
- The typo runs had the same mtime clue available but didn't use it (they spell-checked), so they stand.

## OpenTelemetry note

Claude Code exports `claude_code.token.usage` as delta points. Through the Collector's Prometheus exporter some runs
lost their first point, so Prometheus under-counted them (e.g. 92k instead of 107k). Summing the raw points from the
Collector's file (`otel_totals.py`) matches Claude Code's report exactly. `run.sh` now asks for cumulative temporality.

## Run it

```sh
(cd ../usage-limits && docker compose up -d)   # Collector :14317 (raw points in ../usage-limits/out/telemetry.json)
./run.sh typo 1                                # fresh Django copy in ~/.cache/tiny-jobs/typo-1, one headless run
./run.sh failing_test 7
python3 otel_totals.py                         # OTel tokens per run next to Claude Code's report
```

Django's tests need Python >= 3.12 with asgiref, sqlparse and tblib; `run.sh` makes that venv with uv and puts it
first on PATH, with the work copy on PYTHONPATH. Every run uses your own plan's limit.
