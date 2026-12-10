# Big file reads: 4 ways to ask Claude Code about a big PDF and a big CSV

The lab behind [Claude Code Tokens: 4 Ways to Ask About a Big PDF, Measured](https://www.youtube.com/watch?v=vyPU1aPcAfM). A fictional freight company's
275-page annual report (PDF) and a 520,000-row sales file (CSV), three questions each, asked four ways, three fresh
sessions per cell (24 in all). Every number in the video comes from `recorded_runs.txt` and `out/`.

| Arm | What changes |
|---|---|
| A | Just ask: `prompts/<file>.txt` |
| B | The same, plus "Search the file for the parts you need before you read anything." |
| C | The same, plus "Use a subagent to find the answers and report back." |
| D | The prompt of A, with the SparseRead v0.1.4 plugin in auto mode |

## Run it

```sh
uv run -q --no-project --with reportlab gen_files.py      # ~/.cache/big_file_reads/{pdf_case,csv_case,answer_key.json}
mkdir -p out && touch out/telemetry.json && chmod 666 out/telemetry.json && chmod 777 out
docker compose up -d                                         # Collector 25317, Prometheus 25090, Grafana 25000
python3 -I run_arm.py pdf A 1                                 # one session; or ./batch.sh for all of them
python3 -I grade.py && python3 -I analyze.py                  # blind grades, then the per-run and per-cell tables
```

Each session runs headless in its own copy of the folder under `~/.cache/big_file_reads/runs`, outside any repo, with
`--setting-sources project` and `--strict-mcp-config`, so nothing else loads. Telemetry carries `lab.file`, `lab.arm`
and `lab.run`; the Collector deletes identity fields (email, account ids, session id) before storing anything.
Arm D needs SparseRead installed in `~/.sparseread/claude` (see github.com/Liuzedooong/SparseReading).

The run spends your Claude usage: the 12 PDF sessions used 0.09M to 3.4M tokens each (most of it cache reads).

## Files

- `gen_files.py`: the PDF, the CSV and `answer_key.json` (fixed seed; the answers are known by construction).
- `run_arm.py`, `batch.sh`: one session / every session. `prompts/`: the exact prompts.
- `grade.py`: blind grading against the key. `analyze.py`: tokens from the OTel file, joined with grades and SparseRead's log.
- `recorded_runs.txt`: the recorded results. `out/`: answers, grades, run records, SparseRead logs and
  `telemetry.json`, the raw OTel export (identity fields deleted by the Collector, local paths replaced with `~`; the home folder in Claude Code project folder names reads `-home-user-`).
  The transcripts are not committed: 424 MB of page images.
