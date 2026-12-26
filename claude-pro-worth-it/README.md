# Is Claude Pro worth it for Claude Code? Get your own number

Behind "Is Claude Pro Worth It for Claude Code? I Counted a Whole Month" (Observability Labs). Every number about my month comes
from `out/my_month.json`, recorded from 27 November to 25 December 2026 on a $20 Claude Pro plan.

## Your own month, in one command

```
python3 -I my_month.py
```

Python 3.10 or newer, nothing to install. It reads the session files that Claude Code keeps on your computer, in
`~/.claude/projects`. It uses times, model names, token counts and the limit notices, and nothing else. It sends nothing
anywhere, and it never prints a message, a folder or a project name.

| Line | What it means |
|---|---|
| at API prices | what your month would have cost if you paid for every token |
| a normal day | the middle day, so one very busy day doesn't move it |
| a $20 plan is paid | after this many normal days the plan costs less than the API. `--plan 100` for Max |
| saving to the cache | text that Claude read for the first time |
| rereading the cache | text it had read before. It reads the whole conversation again at every step |
| stopped by a limit | each stop once, with the number of sessions that were working just before it |
| five-hour windows | how many ended at the limit, split by how many sessions ran at the same time |

My own output is in `out/my_month.txt`. I cut the clock times from my own files, so a stop has only its
date, and a meter reading has the minutes since the first one. Your screen shows the times. More options: `python3 -I my_month.py --help`.

## What it can't tell you

- **It is a price tag, not a bill and not "savings".** With a price on every question, you would ask fewer questions.
- Claude Code deletes old session files. The default is 30 days (`cleanupPeriodDays` in its settings).
- Two accounts on one computer are added up, because the files don't say which account paid for an answer. If a program is
  signed in to another account, leave it out: `--without claude-desktop`. (`session-owner` in a file is the account that
  opened the session. It does not change when you log in again.)
- The prices in the script are from 25 December 2026. If they change, change them at the top of the file.

## How I checked my numbers

| Question | Answer | File |
|---|---|---|
| Is the price list right? | 4,088 of 4,089 requests from my labs come out the same as the cost that Claude Code reports through OpenTelemetry (`claude_code.api_request`, `cost_usd`) | `check_prices.py`, `out/price_check.json` |
| Was it all one plan? | The desktop app was on another account and is not counted. The rest was stopped by the same limits at the same moment, and the weekly meter fits only with all of it | `out/my_month.json` |
| What fills the five-hour limit? | 60 readings of the meter next to the telemetry, on 25 December. New text and answers explain it to 1.1 points of 100. Rereading hardly counts | `meter_fit.py`, `out/meter_fit.json` |

`check_prices.py` and `meter_fit.py` need the raw telemetry and the session files, which stay private. They are here so that
you can see how it was done. The meter was measured on one account on one day, and the limits can change.

## From the other labs

- 10 reports about one broken shop, 10 right causes, 4 with a wrong claim: `../incident-rca`
- 42 reviews with ten planted bugs, all ten found every time: `../claude-code-review`
- One job at low and at max effort, 1.5% and 47.5% of a five-hour window: `../effort-levels`
