# Pilot, T1 (bug fix), 2026-12-12, one run each

| | Claude Code 2.1.346 | Antigravity CLI 1.5.29 (telemetry service.version; it self-updated from 1.5.26 at 12:31, before pilot2) |
|---|---|---|
| model | claude-opus-5-5, effort high | gemini-4-hydrogen (High) |
| wall time (external timer) | 19.7 s | 63.0 s |
| model calls | 5 api_request events | 11 "chat gemini-4-hydrogen" spans |
| input / cache read / cache write / output | 10 / 82,172 / 10,594 / 1,855 | 39,700 / 123,521 / 0 / 4,088 |
| token total (all four) | 94,631 | 167,309 |
| cost | $0.138 (Claude Code's own list-price estimate) | no cost field exported |
| hidden tests | 44/44 | 44/44 |
| tests it added | 0 | 6 (visible suite 17 to 23 in the first agy run, 21 in the second) |

Checks:
- agy exports OTel only over http/protobuf or http/json; with grpc it logs "unsupported OTLP traces protocol" and
  skips export (first agy pilot run: 64.0 s, 44/44, no telemetry).
- agy span sums equal its --output-format json usage exactly (11 chat spans = 11 antigravity.gen_ai.usage logs).
  agy's own total_tokens (43,788) excludes cache reads.
- Claude Code api_request sums equal its JSON usage exactly.
- Claude Code loaded 6 default-bundle plugins (shipped with it), no user plugins; agy loads its builtins. Both are
  each tool's defaults.
- agy spans: invoke_agent, chat <model> (gen_ai.usage.*), execute_tool <name>, step spans; logs antigravity.hook,
  antigravity.tool.execution, antigravity.gen_ai.usage, antigravity.execution.completed. No antigravity.cost.* seen.
