# subagents: does a Claude Code subagent save your context or spend your limit?

Behind "Claude Code Subagents: Genius or Just Expensive?" (Observability Labs). Every number in the video comes from
`out/summary.md`, `out/requests.csv` and `out/grades.json`.

Recorded 2026-12-22 with Claude Code 2.1.354 on a Claude Pro login (no API key), main model Opus 5.5 at high effort,
otelcol-contrib 0.162.0. Same harness as `../plugins_cost`: one headless `claude -p` per turn on one session,
`--strict-mcp-config`, no plugins, nothing from `~/.claude`.

## The runs

The repo is `berthline` from `../context_window/make_repo.py` (fixed seed), cut to 16 modules of about 600 lines
(about 20 KB each). `gen_plans.py` builds it and writes the prompts and `answer_key.json` from the generated code.

| Job | Turns | What it asks |
|---|---|---|
| small | 1 | the default limit and rule of one function in one file |
| chat | 11 | turn 1: read 12 modules in full, one table row each (function count, the highest limit, its name and rule); turns 2-11: one detail each (ranking key, status threshold, status word) that the table does not hold |

| Arm | Set-up |
|---|---|
| main | the main session does everything; the subagent tool is turned off (`--disallowedTools Agent Task`) |
| sub | a project subagent `module-reader` (Read, Grep, Glob), `model: inherit` (Opus 5.5) |
| haiku | the same subagent with `model: haiku` |

In `sub` and `haiku` only the first prompt asks for the subagent; the follow-ups don't mention it, so the main
session decides whether to send them back to the subagent (`SendMessage`) or look them up itself. 3 runs of each
job and arm: 18 sessions.

## Where the numbers come from

- **Cost and tokens**: Claude Code's own `api_request` events. `query_source=sdk` is the main session,
  `agent:custom` is the subagent. Cost is Claude Code's `cost_usd` (API prices).
- **Main-chat size**: input + cache read + cache write of the largest main-session request in a turn.
- **Grades**: `analyze.py` checks every answer against `answer_key.json` with fixed patterns.

## Run it

```sh
python3 -I gen_plans.py                     # ~/.cache/subagents_lab/repo, prompts/, answer_key.json
touch out/telemetry.json && chmod 666 out/telemetry.json && chmod 777 out
docker compose up -d                        # Collector on 127.0.0.1:28517 (gRPC); export in out/telemetry.json
./batch1.sh && ./batch2.sh                  # small_main_1 and small_sub_1 were the pilot: python3 -I drive.py <arm> 1 --plan small
python3 -I analyze.py                       # out/requests.csv, out/grades.json, out/summary.md
docker compose down
```

The runs use your own plan's limits. `drive.py` points `CLAUDE_CONFIG_DIR` at a separate, signed-in config
(`~/.cache/plugins_cost/config` here); sign in to any empty config dir once with `claude auth login`.

## Privacy

`collector.yaml` deletes `user.email`, `user.id`, `user.account_uuid`, `user.account_id` and `organization.id`, and
hashes `session.id`. Raw telemetry, transcripts, per-turn answers and debug logs are git-ignored.
