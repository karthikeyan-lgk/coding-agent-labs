# Coding agent labs

Runnable labs from the Observability Labs videos on tracing and monitoring AI coding agents
(Claude Code, Gemini CLI, Codex) with OpenTelemetry. One folder per video; each has its own README.

| Folder | Video |
| --- | --- |
| [claude-code-ci](claude-code-ci/) | [Claude Code in CI: Trace Every Headless Run with OpenTelemetry](https://www.youtube.com/watch?v=I__8dSsPuyE) |
| [usage-limits](usage-limits/) | [Claude Isn't Counting Your Words (How to Save Tokens in Claude Code)](https://www.youtube.com/watch?v=EaB4RY5l5ko) |
| [background-agents](background-agents/) | [Claude Code Read 52,000 Tokens to Write 4 Words](https://www.youtube.com/watch?v=W1q4JKqgd2A) |
| [graphify](graphify/) | [Graphify’s 71x Claim: Tested with 160 Claude Code Runs](https://www.youtube.com/watch?v=qugfWfvr6rA) |
| [video-builds](video-builds/) | [I Built a 3D Short with Only One Text File](https://www.youtube.com/watch?v=xGFiqQWwP-w) and [Claude Code Animation: HyperFrames vs Remotion, Same Video, Measured](https://www.youtube.com/watch?v=NIcNbLtOnuM) |
| [effort-levels](effort-levels/) | [Claude Code Effort Levels Tested: Max Cost 23x More, Low Shipped a Bug](https://www.youtube.com/watch?v=Iwkian_O2c8) |
| [fable-vs-opus](fable-vs-opus/) | [Fable 5.2 vs Opus 5.5 in Claude Code: Same 5 Prompts, Measured](https://www.youtube.com/watch?v=CeH4KlnmQtY) and [How to Use Claude Code for Free: I Tested 4 Free Models (Real Numbers)](https://www.youtube.com/watch?v=9CluUS52Fdg) |
| [tiny-jobs](tiny-jobs/) | [Claude Code Used 128,000 Tokens to Swap Two Letters](https://www.youtube.com/shorts/3Osnpu4gVpU) and [Claude Code Ran 20,042 Tests to Fix One Character](https://www.youtube.com/shorts/NxI8-VcSrbg) |
| [incident-rca](incident-rca/) | [Would You Put Claude Code On Call? I Tested It on a Fake Outage](https://www.youtube.com/watch?v=uV8mmJU-MaA) |
| [big-file-reads](big-file-reads/) | [Claude Code Tokens: 4 Ways to Ask About a Big PDF, Measured](https://www.youtube.com/watch?v=vyPU1aPcAfM) |
| [agent-teams](agent-teams/) | [Claude Code Agent Teams: 3 Agents vs 1, Measured](https://www.youtube.com/watch?v=R86aeN1ODqA) |
| [context-window](context-window/) | [Claude Code Context Window: What Auto-Compact at 400K Actually Keeps](https://www.youtube.com/watch?v=VCVYFkhc0qk) |
| [antigravity-vs-claude-code](antigravity-vs-claude-code/) | [Antigravity vs Claude Code: Same Task, Measured with OpenTelemetry](https://www.youtube.com/watch?v=CsAnS2Wsz60) |
| [claude-code-skills](claude-code-skills/) | [Claude Code Skills: What Each Skill Really Costs in Tokens](https://www.youtube.com/watch?v=qtfrSUQHUik) |
| [claude-code-hooks](claude-code-hooks/) | [Why Your Claude Code Setup Is Failing (And How To Fix It)](https://www.youtube.com/watch?v=I-_pQP0OMaU) |
| [claude-code-plugins](claude-code-plugins/) | [5 Claude Code Plugins: Which Ones Would You Delete?](https://www.youtube.com/watch?v=rRK0wKUo4JE) |
| [claude-code-subagents](claude-code-subagents/) | [Claude Code Subagents: Genius or Just Expensive?](https://www.youtube.com/watch?v=KsJXA9H9KAo) |
| [claude-code-mcp](claude-code-mcp/) | [Claude Code MCP: Dead, or Are You Using It Wrong?](https://www.youtube.com/watch?v=jnzsD_scXj4) |
| [claude-code-review](claude-code-review/) | [Claude Code Review: Would You Trust It With 10 Planted Bugs?](https://www.youtube.com/watch?v=YIyObK56vNs) |
| [claude-pro-worth-it](claude-pro-worth-it/) | [Is Claude Pro Worth It for Claude Code? I Counted a Whole Month](https://www.youtube.com/watch?v=Ymhcctiym60) |

Everything runs locally with Docker. Claude Code telemetry carries your email and account IDs; every lab's
Collector deletes them before anything is stored.
