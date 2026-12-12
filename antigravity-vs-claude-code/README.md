# Antigravity vs Claude Code lab

Same three coding tasks for Claude Code and Antigravity CLI (agy), graded by hidden tests, with both tools'
OpenTelemetry in one Collector.
Video: [Antigravity vs Claude Code: Same Task, Measured with OpenTelemetry](https://www.youtube.com/watch?v=CsAnS2Wsz60).

Raw per-run JSON and `out/telemetry.json` are not published: they carry account and organisation IDs.
The summaries in `out/summary/` are computed from them.

| Path | What |
|---|---|
| `repo_template/` | "parcelhub", the demo repo each run starts from (visible pytest suite) |
| `prompts/t1..t3.txt` | The task prompts, identical for both tools, written before any run |
| `hidden_tests/t1..t3/` | Hidden tests; the grader copies them into a clean copy after the run, never into the workspace |
| `tools/gen_labels.py` | Writes `repo_template/parcelhub/labels.py` (the T3 refactor target) |
| `tools/dates_fixed.py` | T1 fixed; T2 and T3 start from it so the visible suite is green |
| `run_one.sh <cc\|agy> <t1\|t2\|t3> <repeat>` | Fresh workspace in `~/avc_runs/`, one run, external timer, then grade |
| `grade.py` | Visible + hidden test counts, appended to `out/grades.jsonl` |
| `docker-compose.yaml`, `collector.yaml` | Collector (27317 gRPC / 27318 HTTP) to `out/telemetry.json`, traces also to Jaeger (27686) |

Models (matched top tier, high effort): Claude Code `claude-opus-5-5 --effort high`; agy `Gemini 4 Hydrogen (High)`
(the only family agy offers on this plan).

agy's telemetry settings (`ANTIGRAVITY_OTEL_*`) are not in its docs or changelog; they were found in the 1.5.26
binary and verified in the pilot. Traces and logs export over http/protobuf or http/json only (gRPC is skipped with a
line in agy's own log). All 18 runs used agy 1.5.29 (it updates itself) and Claude Code 2.1.346.

Results: `out/summary/runs.md` (`python3 summarize.py`).

`out/` is git-ignored except `out/summary/`: raw telemetry and transcripts can carry account details.

Start: `docker compose -p avc up -d` (first time: `touch out/telemetry.json && chmod 666 out/telemetry.json`).
Stop: `docker compose -p avc down`.
