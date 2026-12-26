# Coding agent labs

Runnable labs from the Observability Labs videos on tracing and monitoring AI coding agents
(Claude Code, Gemini CLI, Codex) with OpenTelemetry. One folder per video; each has its own README.

| Folder | Video |
| --- | --- |
| [claude-code-ci](claude-code-ci/) | [Why Your Claude Code Runs Are Costing You 3x More Than Expected](https://www.youtube.com/watch?v=I__8dSsPuyE) |
| [usage-limits](usage-limits/) | [Claude Code vs. Tokens: How to save your usage](https://www.youtube.com/watch?v=EaB4RY5l5ko) |
| [background-agents](background-agents/) | [The 21% token tax you didn't know about](https://www.youtube.com/watch?v=W1q4JKqgd2A) |
| [graphify](graphify/) | [Graphify’s 71x Claim: Tested with 160 Claude Code Runs](https://www.youtube.com/watch?v=qugfWfvr6rA) |
| [video-builds](video-builds/) | [I Built a 3D Short with Only One Text File](https://www.youtube.com/watch?v=xGFiqQWwP-w) and [HyperFrames vs Remotion: My Claude Code Experiment](https://www.youtube.com/watch?v=NIcNbLtOnuM) |
| [effort-levels](effort-levels/) | [I Tested Every Claude Code Effort Level: One Is Broken](https://www.youtube.com/watch?v=Iwkian_O2c8) |
| [fable-vs-opus](fable-vs-opus/) | [I Tested Claude Fable 5.2 So You Don't Have To](https://www.youtube.com/watch?v=CeH4KlnmQtY) and [I Tested 4 Free Models for Claude Code: Can You Really Code for $0?](https://www.youtube.com/watch?v=9CluUS52Fdg) |
| [tiny-jobs](tiny-jobs/) | [Claude Code just wasted 128,000 tokens on a typo](https://www.youtube.com/shorts/3Osnpu4gVpU) and [How I Saved 45 Minutes on a Simple Bug Fix](https://www.youtube.com/shorts/NxI8-VcSrbg) |
| [incident-rca](incident-rca/) | [Would You Put Claude Code On Call? I Tested It on a Fake Outage](https://www.youtube.com/watch?v=uV8mmJU-MaA) |
| [big-file-reads](big-file-reads/) | [Claude Code Tokens: 2.3 Million on One PDF. Would You Pay That?](https://www.youtube.com/watch?v=vyPU1aPcAfM) |
| [agent-teams](agent-teams/) | [Claude Code Agent Teams: 3 Agents vs 1, Measured](https://www.youtube.com/watch?v=R86aeN1ODqA) |
| [context-window](context-window/) | [I Tested Claude Code's 400K Context Window: Here’s What Gets Deleted](https://www.youtube.com/watch?v=VCVYFkhc0qk) |
| [antigravity-vs-claude-code](antigravity-vs-claude-code/) | [Antigravity vs Claude Code: Which Agent Actually Costs More?](https://www.youtube.com/watch?v=CsAnS2Wsz60) |
| [claude-code-skills](claude-code-skills/) | [Claude Code Skills: Worth 11,000 Extra Tokens Every Turn?](https://www.youtube.com/watch?v=qtfrSUQHUik) |
| [claude-code-hooks](claude-code-hooks/) | [Why Your Claude Code Setup Is Failing (And How To Fix It)](https://www.youtube.com/watch?v=I-_pQP0OMaU) |
| [claude-code-plugins](claude-code-plugins/) | [5 Claude Code Plugins: Which Ones Would You Delete?](https://www.youtube.com/watch?v=rRK0wKUo4JE) |
| [claude-code-subagents](claude-code-subagents/) | [Claude Code Subagents: Genius or Just Expensive?](https://www.youtube.com/watch?v=KsJXA9H9KAo) |
| [claude-code-mcp](claude-code-mcp/) | [I Tested Claude Code MCP So You Don't Have To](https://www.youtube.com/watch?v=jnzsD_scXj4) |
| [claude-code-review](claude-code-review/) | [I Planted 10 Bugs in Claude Code - Here’s What It Missed](https://www.youtube.com/watch?v=YIyObK56vNs) |
| [claude-pro-worth-it](claude-pro-worth-it/) | [Is Claude Pro Worth It for Claude Code? I Counted a Whole Month](https://www.youtube.com/watch?v=Ymhcctiym60) |

Everything runs locally with Docker. Claude Code telemetry carries your email and account IDs; every lab's
Collector deletes them before anything is stored.
