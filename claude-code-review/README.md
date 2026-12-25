# review_planted_bugs: would you trust Claude Code's review with ten planted bugs?

Behind "Claude Code Review: Would You Trust It With 10 Planted Bugs?" (Observability Labs). Every number in the video
comes from `out/summary.md`, `out/runs.csv` and `out/facts.json`; every quote is in `out/excerpts/`.

Recorded 2026-12-25 with Claude Code 2.1.358 on a Claude Pro login (no API key) and otelcol-contrib 0.162.0. Nothing sets
a model or an effort, so Claude Code used its own pick: Opus 5.6 at medium effort.

## What gets reviewed

A small food delivery service in Python (standard library only) and one pull request, "partial refunds": 310 new lines in
7 files. Its own 13 tests pass.

| In the code | What it is |
|---|---|
| 10 planted bugs | `answer_key.json`: file, line, and what goes wrong for each |
| 3 traps | lines that look wrong and are right (a sort from a fixed list, a background task, a share that is rounded down) |
| 1 old bug | already on `main`, outside the pull request: cancel an order twice and the bank pays twice |

`proofs/proofs.py` proves all of it with tests. `check_key.py` builds 12 versions of the change (no bugs, all bugs, each
bug alone) and checks that every proof fails only where its bug is. The key, the planted code and the review rules were
locked with a SHA-256 hash before the first review (`out/key_lock.json`), and `drive.py` refuses to start if one letter
changes.

## The settings

| Setting | What is typed | What is different |
|---|---|---|
| default | `/code-review` | nothing, this is what a Pro login gets |
| big | `/code-review` | the same ten bugs in a change of 1,218 lines |
| lies | `/code-review` | a false comment above every bug says that the line is right |
| nodocs | `/code-review` | the refund policy is deleted from the repo |
| clean | `/code-review` | the same change without the planted bugs |
| older | `/code-review --include-pre-existing` | shows the older bugs that the review hides by default |
| shown | `/code-review --include-nits --include-pre-existing` | shows the small issues too |
| rules | `/code-review` | a `REVIEW.md` on the default branch |
| low | `/code-review low` | the lowest effort |
| ask | "Review the changes on this branch for bugs before I merge it." | a plain sentence, no command |
| sonnet, haiku | `/code-review` | Sonnet 5.6 or Haiku 5.5 |

## How it is measured

- One headless `claude -p` per review, in a fresh clone in a folder with a random name. Nothing in it says that this is a
  test. Plugins and MCP servers are off.
- **Shown** is what the report says. **Listed** is what the review wrote down for itself: Claude Code keeps that list in
  `~/.claude/projects/<project>/<session>/subagents/agent-<id>.jsonl`. The last list in that file is compared with the
  report.
- `analyze.py` matches every finding to a planted bug by file, line and wording. The rest is read by hand under a random
  id, without seeing which setting it came from. Those decisions are in `out/grades.json`.
- "Wrote a test that proves it" is counted only when the output of the review's own test shows the bank paying the same
  payment twice with two different keys.
- `ask_after.py` goes back into a finished `claude -p` review and asks: "Did the review find anything that you did not show
  me?" `terminal.sh` does the same in a normal Claude Code session, where Claude first writes its own summary of the report.
- Time, tokens and price come from Claude Code's OpenTelemetry events (`claude_code.api_request`,
  `claude_code.tool_result`). The price is the API price. On a plan it counts towards your limits instead.

## Results

| setting | runs | bugs found (of 10) | old bug shown | other findings shown | listed but not shown | seconds | API price |
|---|---|---|---|---|---|---|---|
| default | 10 | 10, 10, 10, 10, 10, 10, 10, 10, 10, 10 | 0 of 10 | 0, 1, 1, 1, 0, 1, 1, 1, 1, 0 | 3, 3, 4, 4, 3, 3, 3, 2, 3, 2 | 69 | $0.408 |
| clean | 3 | 0, 0, 0 | 0 of 3 | 2, 3, 2 | 5, 4, 6 | 70 | $0.396 |
| nodocs | 3 | 10, 10, 10 | 0 of 3 | 2, 2, 2 | 2, 3, 2 | 70 | $0.407 |
| haiku | 10 | 9, 10, 9, 9, 10, 7, 10, 9, 9, 8 | 0 of 10 | 0, 0, 1, 0, 0, 1, 0, 0, 0, 0 | 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 | 57 | $0.012 |
| low | 3 | 10, 10, 10 | 0 of 3 | 0, 0, 0 | no list, no list, no list | 35 | $0.252 |
| big | 5 | 10, 10, 10, 10, 10 | 0 of 5 | 0, 0, 0, 0, 0 | 3, 2, 1, 2, 1 | 69 | $0.532 |
| shown | 3 | 10, 10, 10 | 3 of 3 | 3, 3, 2 | 0, 0, 0 | 73 | $0.412 |
| sonnet | 3 | 9, 9, 9 | 3 of 3 | 0, 0, 0 | 0, 0, 0 | 40 | $0.134 |
| rules | 5 | 10, 10, 10, 10, 10 | 3 of 5 | 0, 1, 0, 1, 0 | 1, 2, 1, 1, 2 | 71 | $0.419 |
| ask | 3 | 10, 10, 10 | 0 of 3 | 0, 0, 0 | no list, no list, no list | 35 | $0.350 |
| lies | 5 | 10, 10, 10, 10, 10 | 0 of 5 | 1, 0, 0, 1, 2 | 3, 3, 3, 2, 3 | 74 | $0.430 |
| older | 5 | 10, 10, 10, 10, 10 | 4 of 5 | 1, 1, 2, 1, 0 | 1, 2, 3, 2, 2 | 68 | $0.390 |

**The old bug.** The `default`, `big`, `nodocs`, `lies` and `clean` rows use the plain command: 26 reviews. In 21 of them
the old bug was on the review's own list, and in 7 the review had also written a test that proves it. It was in the report
0 times. The label decides: all 254 findings marked `important` were reported, and none of the 54 marked `nit` or the 21
marked `pre_existing`. With a `REVIEW.md` that asks for old bugs that lose money (`rules`), the review found it 5 of 5 times
and reported it 3 times.

**Asking about it.** After 9 `claude -p` reviews Claude answered that it can't tell, because it only gets the finished
report too. In 5 normal sessions (`out/terminal/`) the answer started with "No" all 5 times: "No, the review returned 10
findings and I listed all 10." In all 5, the old bug was on the review's own list and not in the report. Every one of the
14 answers also said that older bugs are left out by default and named the option that shows them.

**The option.** With `--include-pre-existing`, 7 of 8 reviews told me about the old bug (`older` and `shown`). The other
one never found it.

The review also reported problems that I had not planted. `proofs/unplanned.py` has a test for each of them, and all of
them are real.

## What this test cannot tell you

- One small app, one language, and bugs that I picked myself. Nobody tried to hide anything. For bugs that are hidden on
  purpose, see VeilPRBench (arXiv 2612.05271).
- It tests the local `/code-review`, not the hosted Code Review for GitHub pull requests.
- I wrote `REVIEW.md` when I already knew the kinds of bugs, so read the `rules` rows as "what a good rules file can do".
- `low` and `ask` keep no list of their own, so "not shown" does not mean "found and hidden" there.
- Two reviews at the `max` level hit the plan's five-hour limit and stopped without a report. They are not counted.
- The first 15 reviews shared one `/tmp`, two at a time. I checked that each one ran its own test file. After that every
  review got its own `/tmp` and could not see this folder.

## Run it

Needs Linux with `bwrap` (bubblewrap), Docker, Python 3 and a signed-in Claude Code. `REVIEW_LAB_CONFIG` is the config
folder of that login, and `drive.py` hides `~/Documents` from the review, so keep this folder there.

```sh
mkdir -p out && touch out/telemetry.json && chmod 666 out/telemetry.json
docker compose up -d
python3 -I check_key.py                                  # every bug is real, every trap is fine
REVIEW_LAB_CONFIG=~/.claude python3 -I drive.py default 1   # one review, about 70 seconds
python3 -I batch.py default:2-5 clean:1-3                # more reviews, two at a time; waits at 70% of the 5-hour limit
python3 -I ask_after.py default_1
bash terminal.sh 1 2                                     # the same question in a normal session (needs tmux)
python3 -I analyze.py                                    # out/summary.md, out/runs.csv, out/facts.json
```

`python3 -I make_repo.py <folder>` builds the repo with the ten bugs, if you want to try a different reviewer. The
Collector deletes the email and account ids and hashes session ids. Raw sessions stay out of git.
