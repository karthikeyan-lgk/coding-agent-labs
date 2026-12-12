# Claude Code context window: watch it fill, then see what compaction keeps

The lab behind [Claude Code Context Window: What Auto-Compact at 400K Actually Keeps](https://www.youtube.com/watch?v=VCVYFkhc0qk) (Observability Labs). Every number in the video comes from
`recorded_runs.txt` and `out/`.

Recorded 2026-12-11 with Claude Code 2.1.345 on a Claude Pro login (no API key), Sonnet 5.5, otelcol-contrib 0.162.0,
Prometheus 3.15.0 and Grafana 13.2.4. Claude Code's own default plugins loaded in every session; this machine's
CLAUDE.md, settings, plugins and MCP servers did not (`--setting-sources project`, `--strict-mcp-config`).

## The runs

The repo is `berthline`, a generated harbour berth-scheduling service (`make_repo.py`, fixed seed): 32 modules of
about 1,400 lines, so one full Read of a module is about 21,500 tokens, plus one big log file.

| Run | Window | What it does |
|---|---|---|
| R1 `r1_fill` | default | read modules one per turn until auto-compaction fires, then two more |
| R2 `r2_big` | default | read `docs/berth_events.log` once, then ten turns that read nothing |
| R3 `r3_auto` | 100K | five planted facts, fill until auto-compaction, ask for the facts |
| R3 `r3_manual` | 100K | the same facts, fill to just before the auto point, `/compact`, ask |
| R3 `r3_handoff` | 100K | the same facts, fill, write `HANDOFF.md`, `/clear`, read it, ask |
| R4 `r4_*` | 100K | the same ten lookups four ways: default, `/clear` between tasks, targeted reads (`CLAUDE.md`), SparseRead auto |
| R5 `r5_detail_auto` | 100K | read three modules (compacts on the third), then ask from memory for a limit and a rule ID from the first two |
| R5 `r5_detail_none` | default | the same reads and questions with no compaction (the control) |

R3 and R4 set `CLAUDE_CODE_AUTO_COMPACT_WINDOW=100000`, the documented way to move the auto-compact point
(https://code.claude.com/docs/en/model-config). That lets a compaction happen after three module reads instead of
about seventeen, so the twenty-one comparison runs cost a quarter of the tokens. R1 and R2 show the default.

## Where the numbers come from

- **Request size**: `input_tokens + cache_read_tokens + cache_creation_tokens` of each main-thread `api_request` event
  (`query_source=repl_main_thread`), which is everything the model was sent. The status line's
  `context_window.used_percentage` (exported by `limit_meter.py`) is the cross-check.
- **Compactions**: Claude Code's own `compaction` event: `trigger` (auto or manual), `pre_tokens`, `post_tokens`.
  The summary request itself is an `api_request` with `query_source=compact`.
- **Recall and lookups**: graded by `analyze.py` against `answer_key.json` with fixed patterns.

## Run it

```sh
python3 make_repo.py ~/.cache/context_window/berthline
python3 gen_plans.py ~/.cache/context_window/berthline      # prompts/ and answer_key.json
mkdir -p out && touch out/telemetry.json && chmod 666 out/telemetry.json && chmod 777 out
docker compose up -d                  # Collector 26317/26318, Prometheus 26090, Grafana 26000 ("Claude Code context")
./batch.sh                            # every run; waits if the 5-hour limit passes GUARD (70%)
python3 -I analyze.py                 # out/requests.csv, out/compactions.csv, out/grades.json and the tables
docker compose down
```

Sessions are interactive (tmux, `drive.py`), because only interactive sessions run the status line. They use your
own plan's limits. The SparseRead arm needs SparseRead in `~/.sparseread/claude` (github.com/Liuzedooong/SparseReading).

## Privacy

`collector.yaml` deletes `user.email`, `user.id`, `user.account_uuid`, `user.account_id`, `session.id` and
`organization.id` before anything is stored. Session transcripts (`out/transcripts/`) carry account ids and are not
committed.
