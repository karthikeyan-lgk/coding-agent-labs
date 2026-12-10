# Agent teams: a lead with 3 teammates vs one Claude Code session

The lab behind [Claude Code Agent Teams: 3 Agents vs 1, Measured](https://www.youtube.com/watch?v=R86aeN1ODqA). Three jobs
on a small fictional warehouse codebase (the `depot` package), each done three times by one session working alone and
three times by a lead with three teammates: 18 interactive sessions. Every number in the video comes from
`recorded_runs.txt` and `out/`.

| Job | What it is | Hidden tests |
|---|---|---|
| 1 | Three features in three separate modules (pricing, dates, stock CSV) | 31 |
| 2 | One bug that runs through three modules (money, invoice, orders) | 11 |
| 3 | Six independent modules (cron, query, ledger, binpack, ratelimit, routes) | 69 |

## Run it

```sh
mkdir -p ~/.cache/agent_teams && cp -r templates ~/.cache/agent_teams/templates
python3 -m venv ~/.cache/agent_teams/venv && ~/.cache/agent_teams/venv/bin/pip install pytest
mkdir -p out && touch out/telemetry.json && chmod 666 out/telemetry.json && chmod 777 out
docker compose -p teams up -d            # Collector 34317, Prometheus 39090, Grafana 33000 (all on 127.0.0.1)
python3 -I run_arm.py 1 team 1           # one session; ./batch.sh (jobs 1-2) and ./batch3.sh (job 3) run the rest
python3 -I analyze.py                    # per-run, per-agent table from the transcripts
python3 -I lead_share.py                 # the lead's share of tokens and cost, from the OTel metrics
```

Agent teams need an interactive session (with `claude -p` the lead doesn't spawn teammates), so `run_arm.py` starts
`claude` in a detached tmux window, types the prompt and waits for the session to create `LAB_DONE`. Each run gets its
own copy of `templates/task<N>` under `~/.cache/agent_teams/runs`, outside any repo, with its own git repo,
`--setting-sources project` and `--strict-mcp-config`, so nothing else loads. Both arms get the same tool list with
agent teams switched on; the solo arm is told to work alone and has the Agent tool removed. The exact prompts are in
`out/excerpts/prompts.txt`.

Telemetry carries `lab.task`, `lab.arm` and `lab.run`. The Collector deletes identity fields (email, account ids,
organization id) before storing anything. `session.id` is kept: a team reports under one session, and the metric
attribute `query_source` (main = the lead, subagent = the teammates) is what splits it.

Claude Code sends metrics as deltas, and Prometheus loses part of a series that goes quiet (a teammate waiting).
`replay.py` rebuilds the running totals from `out/telemetry.json` for the Grafana dashboard (steps in its docstring).

The run spends your Claude usage: a team run used 0.5M to 1.1M tokens, a solo run 0.1M to 0.2M (most of it cache reads).

## Files

- `templates/`: the starting repo for each job, exactly as the recorded runs got it (`TASK.md` inside).
  `tasks/`, `repo_base/`, `task3/`, `reference/`: the pieces they were made from, and reference solutions.
- `hidden/`: tests run on the result after each session; the agents never see them.
- `run_arm.py`, `batch.sh`, `batch3.sh`: one session / every session.
- `analyze.py`: time and tokens per agent from the transcripts. `lead_share.py`: the lead's share from the metrics.
  `replay.py`: backfill for Grafana. `grafana/`: the dashboard.
- `recorded_runs.txt`: the recorded results. `out/`: run records, the summary, excerpts quoted in the video, and
  `telemetry.json`, the raw OTel export (identity fields deleted by the Collector, local paths replaced with `~`).
  The transcripts are not committed (12 MB).
