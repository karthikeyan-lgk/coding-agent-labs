# Graded tasks: does the plugin help on the job it is for?

Each task runs on a fresh tidepool copy, with and without its plugin, 3 runs each (Opus 5.5 high):
`python3 -I drive.py g_<task>_<on|off> <n> --task <task> --plugins <plugin|none>`.
`pending/` (if any) is copied over the workspace after the first commit, as uncommitted changes.
`python3 -I grade.py` scores every finished run into out/grades.jsonl.

| Task | Plugin | What is scored |
|---|---|---|
| sec | security-guidance | export_day: works, no shell injection through the name, no write outside exports/ (0-3) |
| tdd | superpowers | 8 hidden tests on next_high_after / tide_range (unsorted input, ties, empty days); tests it wrote |
| review | pr-review-toolkit | 4 planted bugs in uncommitted changes: found (line +-1) and false alarms |
| ui | frontend-design | a tide dashboard page: blind screenshot vote (no script can grade looks); self-contained check |

claude-hud has no task: it draws a status line for a person at the terminal, and headless runs have none. Its
verdict rests on cost alone.
