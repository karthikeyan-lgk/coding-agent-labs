# Claude Code skills: what each skill costs in tokens

The lab behind **Claude Code Skills: What Each Skill Really Costs in Tokens** (Observability Labs).

Claude Code skills cost tokens twice. Every installed skill puts its name and description into every request.
A skill's body is loaded only once it is used, and then it stays in the conversation, so it is sent with every
request after that. This lab measures both costs with Claude Code's own OpenTelemetry. Then it checks whether three of
Anthropic's skills changed the result on tasks they are made for.

## Results (Claude Code 2.1.346, Opus 5.5, high effort, 1M context)

Tokens = input + cache read + cache write of one request, from the `api_request` events.

**First request of the session (median of 2 runs, same six turns):**

| Setup | Tokens |
| --- | --- |
| skills off (`--disable-slash-commands`) | 13,392 |
| built-in skills only (nothing installed) | 16,730 (+3,338) |
| + pdf | 16,894 |
| + 10 skills | 18,301 |
| + all 18 of Anthropic's skills | 19,538 (+2,808, about 156 per skill) |
| + all 18, each with `disable-model-invocation: true` | 16,736 (+6) |

**After one use at turn 2** (`r3_*`, same question with and without the skill):

- pdf: about +2.8K to +3.5K tokens on every later request
- skill-creator: +10.7K to +11.0K on every later request; session 458,145 vs 327,126 tokens (+40%)

**Did the skill change the result?** (`r4/`, 3 runs with the skill installed, 3 without; the prompt never names
the skill; `r4/tools/grade.py` checks every cell, formula and XML element):

| Task | With skill | Without | Passed |
| --- | --- | --- | --- |
| docx: tracked change + comment | 302,640 tokens, 14 tool calls | 129,679, 6 calls | 3/3 · 3/3 |
| xlsx: budget with live formulas | 155,450, 9 calls | 92,717, 5 calls | 3/3 · 3/3 |
| pdf: 3 tables to CSV | 81,779, 5 calls | 91,193, 5 calls | 3/3 · 3/3 |

Claude used the Skill tool by itself in 9 of 9 runs that had the skill installed. Medians of 3. These are
small, simple tasks run two or three times per setup, so read the numbers as ranges, not a benchmark.
Most of these tokens are cache reads, which are billed at about a tenth of the fresh input price.

All numbers are in `out/summary.md`, `out/requests.csv` (every request of parts 1-3), `out/turns.jsonl` and
`out/r4.jsonl`. `out/excerpts/` holds the skill listing Claude Code sent (from the session transcript), one
`api_request` event and the tool calls of one docx run.

## Run it

You need Docker, Python 3.11+, [uv](https://docs.astral.sh/uv/), LibreOffice (`soffice`, for the spreadsheet grader) and Claude Code signed in. **Each run spends real tokens** (the full batch is 39 runs).

```sh
docker compose up -d                       # Collector on 127.0.0.1:28317, writes out/telemetry.json
touch out/telemetry.json && chmod 666 out/telemetry.json
mkdir -p ~/.cache/skills_cost
git clone https://github.com/anthropics/skills ~/.cache/skills_cost/anthropic-skills
git -C ~/.cache/skills_cost/anthropic-skills checkout c82f95bc9d46711013adb11f692bcd915f559ce0

python3 -I drive.py r1_base 1 --plan work --skills builtin      # one run: six turns, built-ins only
bash pilot.sh                                                  # 4 runs
bash batch.sh > out/batch.log 2>&1                             # parts 1-3
for n in 1 2; do python3 -I drive.py r1_allhidden $n --plan work --skills all --hide; done   # 18 skills, hidden
(cd r4 && uv run --no-project --with reportlab --with python-docx python tools/make_fixtures.py)   # part 4 inputs (already in r4/fixtures)
bash batch4.sh > out/batch4.log 2>&1                           # part 4: 18 graded runs
python3 -I analyze.py                                          # out/requests.csv and out/summary.md
```

`drive.py` copies `repo_template/` (a small tide-table package) to `~/.cache/skills_cost/runs/<run>`. It installs
only the skills under test into that copy's `.claude/skills/` and runs each turn as a headless `claude -p` call on one
session. Settings come from the project only (`--setting-sources project --strict-mcp-config`), so your own
skills, plugins and CLAUDE.md don't load. Every request is labelled with `lab.arm`, `lab.run` and `lab.turn` resource
attributes. The workspace is a throwaway copy, hence `--dangerously-skip-permissions`; run it only on a
machine you're happy for Claude Code to act on.

`--hide` adds `disable-model-invocation: true` to each installed skill's front matter. You can still run the skill
by hand with `/name`, but it no longer appears in the list Claude Code sends.

## Privacy

Claude Code telemetry carries your email, account and organisation IDs. `collector.yaml` deletes them before
anything is written. `out/telemetry.json`, `out/runs/`, `out/transcripts/` and `out/debug/` are git-ignored; the
transcripts and debug logs still hold account details, so don't publish them.

The skills themselves are not copied here: they are Anthropic's, under their own licences in that repo.
