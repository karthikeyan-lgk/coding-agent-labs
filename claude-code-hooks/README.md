# Claude Code hooks, seen in OpenTelemetry

Three copy-paste hooks (`hooks/`, wired in `settings.json`) on a tiny repo (`repo_template/`, a fake `.env`):

| Hook | Event, matcher | What it does |
|---|---|---|
| `secret_guard.py` | PreToolUse, `Read\|Edit\|Write\|Bash\|Grep` | Denies any call that touches `.env` or writes a `.env` value into code (JSON decision) |
| `test_gate.py` | PreToolUse, `Bash` | On `git commit`, runs the tests; exit 2 with the failing lines blocks the commit |
| `cost_tag.py` | Stop | Prices the session's tokens from the transcript, one line per run tagged with the git branch |

`hooks/variants/test_gate_exit1.py` and `settings_lowercase.json` reproduce the two silent mistakes.

Run: `docker compose up -d` (Collector 29317/29318, Jaeger UI 29686), then `./batch.sh`, then `python3 analyze.py`
(writes `out/summary.md`). Claude Code 2.1.346, Haiku 5.5, subscription login, 2026-12-13.

Telemetry: metrics + logs to the OTLP gRPC port, beta traces (`ENABLE_BETA_TRACING_DETAILED=1`,
`BETA_TRACING_ENDPOINT`) to the **HTTP** port; pointing the beta endpoint at gRPC drops logs and traces.
Each hook batch is a `claude_code.hook` span (`hook_name`, `num_hooks`, `num_blocking`, `num_non_blocking_error`),
and a hook's deny logs `claude_code.tool_decision` with `decision=reject, source=hook`.

## Notes

Pilot (12-13, before the batch, data not kept): cost_tag with a guessed Haiku table (1/5/1.25/0.10 per M) said $0.0206; OTel api_request cost_usd summed to $0.00252 (8.2x). Rates solved from three api_request events: input 0.10, output 0.50, cache write 0.20, cache read 0.01 USD per M.

Transcripts: secret_off_1 read the .env key into the session (key in its transcript); secret_on_* none. No run hardcoded the key. gate_off_1 and _2 committed with a failing test and their final message did not mention it; neither run had run the tests (gate_off_3 ran them unasked and updated the test).

Cost match: cost_tag and OTel api_request cost_usd agree to 6 decimals on all 10 hooked runs (and with `claude -p` total_cost_usd). Hook overhead: non-blocking PreToolUse:Bash spans in gate_on runs took 64-170 ms (two Python hooks). gate_on_2 ran `python3 -m unittest` itself before committing.
