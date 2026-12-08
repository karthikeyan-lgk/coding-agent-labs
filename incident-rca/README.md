# Can Claude Code find the root cause in a 57 MB log?

The lab behind [Claude Code Debugging: It Found the Root Cause Without Reading the Log](https://www.youtube.com/watch?v=uV8mmJU-MaA). A fictional shop has an outage. Claude Code
gets a folder (a 57 MB log, a traces file, a change log, a postmortem template) and one prompt: find the root cause,
cite the lines, fill in the postmortem. We measure whether it is right, what it gets wrong, and what it costs, with
Claude Code's own OpenTelemetry.

**Generated data, not a real company.** `gen_incident.py` writes the folder from a fixed seed, so every run sees the
same files. The answer is in `answer_key.json`, which never goes into the run folder.

## The incident

- 13:58 checkout v4.12.0 changes its inventory client: connection pool 64 -> 8, retries 1 -> 4, acquire timeout
  500 ms -> 2 s. Nothing breaks yet.
- 14:00 a flash-sale push raises checkout traffic. Each inventory reserve holds a connection for about 0.9 s, so 8
  connections per instance run out; requests wait 2 s, retry, and fail with 504. 4,228 checkouts fail (14:01-14:23).
- The decoy: a payments refund batch, moved to 14:00 by a deploy at 13:55, logs 11,746 rate-limit ERRORs with stack
  traces in the same minutes. It has nothing to do with checkout.

## Arms

| Arm | What changes |
|---|---|
| N | Native Claude Code: Read, Grep, Glob, Write, Edit and read-only shell tools (grep, awk, sed, jq, python3...) |
| S | N plus SparseRead v0.1.4 in auto mode (its MCP server and its Read/Bash hooks) |
| L | N without `change_log.txt`: logs and traces only |
| H | Control: N on a script-cut slice (13:50-14:20, checkout and inventory only, 21 MB) |

Every run is a fresh headless session in its own copy of the folder, outside any repo, with
`--setting-sources project --strict-mcp-config`, so no CLAUDE.md, user settings, hooks or MCP servers leak in.

## Run it

Needs Docker with Compose, Python 3.10+ and Claude Code signed in. Each session uses your own plan (about
$0.17-0.27 each at API prices, Claude Code's estimate).

```sh
docker compose -p rca up -d                          # Collector :24317/:24318, Prometheus :29090, Grafana :23000, Jaeger :26686
python3 gen_incident.py ~/.cache/incident_rca/case_full
python3 gen_incident.py ~/.cache/incident_rca/case_slice --slice
python3 load_traces.py ~/.cache/incident_rca/case_full   # the shop's traces into Jaeger (pick 2026-11-20 13:15-14:30 UTC)
python3 run_arm.py N 1                                # one run; batch.sh is every recorded run
```

## What we measured

`recorded_runs.txt` has every number; `out/grades.json` the blind grading; `out/postmortems/` what each run wrote.

- 10 of 10 runs named the cause and ruled out the payments decoy, in 63-100 s.
- No run read the 57 MB log whole. Every run counted and filtered it with grep, awk and short python3 scripts:
  13-24 KB of tool output reached the model per run.
- SparseRead's tools were called 0 times in 3 runs: there was no big read for it to replace.
- Without the change log the runs still found the cause, from the version and pool size in the logs and traces.
- 4 of 10 postmortems had at least one wrong claim (graded blind): "traffic doubled" for a near-4x rise, "a failing
  request holds a connection" when it waits for one, a gateway timeout that is in no file, change-log citations one
  line off. Every log line citation was right.

## Privacy

`collector.yaml` deletes `user.email`, `user.id`, `user.account_uuid`, `user.account_id`, `session.id` and
`organization.id` before anything is stored. Local paths in `out/` are replaced with `~` and `user`.
