# Claude Code effort levels, measured

The lab behind [Claude Code Effort Levels Tested: Max Cost 23x More, Low Shipped a Bug](https://www.youtube.com/watch?v=Iwkian_O2c8).

One coding job, run with Claude Code at every `--effort` level (low, medium, high, xhigh, max), twice per level, on
Opus 5.5, each run in a fresh, empty folder. Claude sees a written spec and a few example tests. The real tests stay
hidden until it says it's done. Then every program is checked against thousands of random inputs.

## The job

A cron calculator: `next_runs(expr, start, n)` returns the next times a 5-field cron schedule fires.

| Round | Spec | Hidden tests |
| --- | --- | --- |
| 1 | [`task/TASK.md`](task/TASK.md): fields, ranges, steps, names, the day-of-month / day-of-week rule | 36 ([`hidden/`](hidden/)) |
| 2 | [`task2/TASK.md`](task2/TASK.md): adds time zones, daylight saving, `L`, `<d>L` and `<d>#<k>` | 53 ([`hidden2/`](hidden2/)) |

## Run it

```sh
./run_effort.sh <low|medium|high|xhigh|max> <run number>            # round 1
TASK=task2 ./run_effort.sh <level> <run number>                        # round 2
```

Each run calls `claude -p` with `--effort <level>`, logs every step as stream-json, grades the result on the hidden
tests and appends one line to `out/runs.jsonl` (time, tokens, cost, hidden-test result, and the Pro plan's
five-hour and seven-day usage before and after). OpenTelemetry export is on, so the runs also show up in your
collector. Read `run_effort.sh` first: it runs Claude Code headless with `acceptEdits` in the run folder.

## Results (2026-11-20/22)

All 20 runs passed every hidden test. Averages per level, from [`results/runs.jsonl`](results/runs.jsonl):

| Level | Round 1 time | Round 1 cost | Round 2 time | Round 2 cost | 5-hour window per run (round 2) |
| --- | --- | --- | --- | --- | --- |
| low | 24 s | $0.13 | 58 s | $0.26 | 1.5% |
| medium | 43 s | $0.25 | 74 s | $0.30 | 2.0% |
| high | 65 s | $0.33 | 1:53 | $0.44 | 3.5% |
| xhigh | 3:48 | $0.81 | 9:00 | $1.85 | 13.5% |
| max | 14:08 | $3.20 | 31:54 | $5.88 | 47.5% |

Costs are Claude Code's API-rate figures; the runs used a Claude Pro plan.

## The random test

[`fuzz/`](fuzz/) generates random schedules and compares every program in [`results/solutions/`](results/solutions/)
with a reference implementation, which is itself spot-checked against [`hidden2/oracle.py`](hidden2/oracle.py), a
deliberately slow checker that walks forward one minute at a time.

```sh
python fuzz/fuzz1.py 21 3000    # round-1 programs
python fuzz/fuzz2.py 11 3000    # round-2 programs (writes results/fuzz_counts.json)
```

Three of the 20 programs have the same bug: ask for `0 9 */5 * *` (9 am, every 5th day of the month) and they fire
every day. They are both round-1 low runs and round-2 medium run 2 ([`results/demo.jsonl`](results/demo.jsonl)).
None of the 12 high, xhigh or max runs has it.

The spec is ambiguous in two places: a day-of-week step that reaches 7 (`1/2` may or may not include Sunday as 7),
and whether a day field written as `*/N` counts as "restricted" for the day-of-month / day-of-week rule. `fuzz2.py`
skips the first; `fuzz1.py` skips neither, so some round-1 differences it reports come from those readings, not bugs.
The every-5th-day bug above is not ambiguous: with day of week `*`, the spec says only day of month must match.

One task and two runs per level: treat it as one data point, not a law.
