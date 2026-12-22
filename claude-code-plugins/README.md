# plugins_cost: what five popular Claude Code plugins add to every turn

Behind "5 Claude Code Plugins: Which Ones Would You Delete?". Same harness as `../skills_cost` (one headless
`claude -p` per turn, OTel to a local Collector, tidepool repo, the same 6 work turns), with plugins loaded per run
via `--plugin-dir` instead of skills.

## Plugins (sources read before use, commits pinned)

| Plugin | Source | Commit | What it adds |
|---|---|---|---|
| claude-hud | github.com/jarrodwatts/claude-hud | 34bd955 (2026-12-17) | 1 skill (status line setup) |
| superpowers | github.com/obra/superpowers | 522986d (2026-12-11) | 15 skills, a SessionStart hook |
| security-guidance | github.com/anthropics/claude-plugins-official | 03ee161 (2026-12-16) | hooks on SessionStart, UserPromptSubmit, PostToolUse, Stop; its own model reviews (Agent SDK) |
| pr-review-toolkit | same | 03ee161 | 6 agents, 1 command |
| frontend-design | same | 03ee161 | 1 skill |

Clone them to `~/.cache/plugins_cost/src` (`claude-hud`, `superpowers`, `claude-plugins-official`) at those commits.
The runs use their own Claude Code config, `CLAUDE_CONFIG_DIR=~/.cache/plugins_cost/config`: sign in there once
(`claude auth login`), add the three clones as marketplaces and install the five plugins (`claude plugin install`);
each run then turns on only its arm's plugins. Loading them with `--plugin-dir` instead gives security-guidance no
sign-in, so its review never runs (seen in the first pilot).

## Run

```sh
touch out/telemetry.json && chmod 666 out/telemetry.json   # the Collector container must be able to write it
docker compose up -d                 # Collector on 127.0.0.1:28417 (gRPC); export in out/telemetry.json
./pilot.sh                           # none + security-guidance
./batch.sh                           # every arm, 2 runs each
./graded.sh                          # tasks/: each with and without its plugin, 3 runs each, then grade.py
python3 -I analyze.py                # out/summary.md
```

The Collector deletes identity fields; `session.id` is hashed rather than deleted, so security-guidance's own review
sessions can be told apart from the main session. Raw telemetry, transcripts and debug logs are git-ignored.
