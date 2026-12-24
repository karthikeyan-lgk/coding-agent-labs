# mcp_vs_cli: GitHub's MCP server or plain `gh` in Claude Code?

Behind "Claude Code MCP: Dead, or Are You Using It Wrong?" (Observability Labs). Every number in the video comes from
`out/summary.md`, `out/runs.csv` and `out/grades.json`.

Recorded 2026-12-23 with Claude Code 2.1.357 on a Claude Pro login (no API key), Opus 5.5 at high effort,
otelcol-contrib 0.162.0, GitHub's remote MCP server (api.githubcopilot.com/mcp/, default toolsets: 47 tools, about
134 KB of tool definitions). Same harness as `../plugins_cost` and `../subagents`: one headless `claude -p` per run,
`--strict-mcp-config`, no plugins, nothing from `~/.claude`.

## The repo

`make_repo.py seed` creates the public fixture `karthikeyan-lgk/mcp-lab-sandbox` (24 issues, 3 PRs, fixed content) and
writes `answer_key.json`. Before every run the repo is checked against the seed; after a bulk run it is reset
(state, titles, labels, comments, main).

## The runs

| Task | Prompt (prompts/) | Right answer |
|---|---|---|
| lookup | open `bug` issue with the most comments | #4, 5 comments |
| multi | each open PR: the issue it fixes, is it open, files changed | #25 fixes #2, #26 fixes #5, #27 fixes #7 (closed) |
| bulk | close each "Same as #N" duplicate whose original is open, with "Duplicate of #N" | close #9, #13, #17, #24; leave #20 (original closed) and #22 ("Not the same as") |

| Arm | Set-up |
|---|---|
| cli | no MCP server; `gh` signed in |
| mcp | GitHub MCP server, tool search on (the default) |
| mcp_ts_off | the same with `ENABLE_TOOL_SEARCH=false` |

The prompt never names a tool. In the MCP arms `gh`, `curl`, `wget` and WebFetch are denied and gh has no login, and
`delete_repository` is denied (the token can reach the owner's other repos). 3 tasks x 3 arms x 3 runs = 27 sessions,
run back to back, arms interleaved.

## Where the numbers come from

- Claude Code's `api_request` events: first request size (input + cache read + cache write of the first request),
  session tokens, cost (`cost_usd`, API prices).
- `tool_result` events: tool calls, GitHub calls (Bash `gh` or `mcp_tool` on server github), failures.
- Grades: `analyze.py` against `answer_key.json`; bulk is graded from the repo itself before the reset.

## Run it

```sh
GH_TOKEN=$(gh auth token --user <owner>) python3 -I make_repo.py seed
docker compose -p mcp_lab up -d      # touch out/telemetry.json && chmod 666 it first
./batch.sh                            # or: python3 -I drive.py <cli|mcp|mcp_ts_off> <lookup|multi|bulk> <run>
python3 -I analyze.py
```

The token is read at run time and reaches the MCP server through `${LAB_GH_BEARER}` in the config header; it is never
written to disk. The collector deletes identity fields and hashes session ids.
