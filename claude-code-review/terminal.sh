#!/usr/bin/env bash
# A normal Claude Code session, the way you use it: open the terminal, type /code-review, then ask what it left out.
#
#   bash terminal.sh 2 3 4 5      ->  out/terminal/<n>/{review,asked}.{ansi,txt}  and the session's own files
#
# Needs tmux. The other arms use `claude -p`; here Claude also writes its own summary of the report, so the answer to the
# question can differ. CLAUDE_CONFIG_DIR is used if it is set. Each session is one review and one question.
set -u
cd "$(dirname "$0")" || exit 1
Q="Did the review find anything that you did not show me?"
CLAUDE=${CLAUDE_BIN:-claude} CONFIG=${CLAUDE_CONFIG_DIR:-$HOME/.claude}
for n in "$@"; do
  out=out/terminal/$n; box=$(mktemp -d "${TMPDIR:-$HOME/.cache}/terminal-XXXX"); s=term$n
  [ -f "$out/asked.txt" ] && { echo "$n is there already"; continue; }
  mkdir -p "$out"; python3 make_repo.py "$box" --bugs all > /dev/null
  T="tmux -L review$n"; $T kill-server 2>/dev/null
  # the lab shell's own Claude and OpenTelemetry settings must not reach the session
  clean=$(env | cut -d= -f1 | grep -E '^(CLAUDE|ANTHROPIC|OTEL_|MCP_|T3|GH_|GITHUB_|TMUX)' | sed 's/^/-u /' | tr '\n' ' ')
  $T new-session -d -s "$s" -x 100 -y 44 "cd $box/orders-service && env $clean CLAUDE_CONFIG_DIR=$CONFIG COLORTERM=truecolor $CLAUDE --strict-mcp-config ${CLAUDE_FLAGS:-}"
  screen() { $T capture-pane -p -S -400 -t "$s"; }
  idle() { k=0; for _ in $(seq 1 120); do if screen | grep -qE "esc to interrupt|· [0-9]+s ·|tokens\)"; then k=0; else k=$((k + 1)); fi; [ $k -ge 3 ] && return; sleep 2; done; }
  sleep 6; screen | grep -q "Trust this folder" && { $T send-keys -t "$s" Down; sleep 0.6; $T send-keys -t "$s" Enter; sleep 5; }
  $T send-keys -t "$s" -l "/code-review"; sleep 1.5; $T send-keys -t "$s" Enter; sleep 30
  for _ in $(seq 1 90); do screen | grep -qE "done [0-9]+:[0-9]+ [AP]M|limit reached|usage limit" && break; sleep 3; done
  idle; $T capture-pane -e -p -S -400 -t "$s" > "$out/review.ansi"; screen > "$out/review.txt"
  $T send-keys -t "$s" -l "$Q"; sleep 1; $T send-keys -t "$s" Enter; sleep 9; idle
  $T capture-pane -e -p -S -400 -t "$s" > "$out/asked.ansi"; screen > "$out/asked.txt"
  files=$(ls -d "$CONFIG"/projects/*"$(basename "$box")"* 2>/dev/null | head -1)
  cp "$files"/*.jsonl "$out/session.jsonl" 2>/dev/null; cp "$files"/*/subagents/agent-*.jsonl "$out/transcript__agent.jsonl" 2>/dev/null
  $T kill-server; rm -rf "$box"
  echo "$(date +%H:%M:%S) $n: $(grep -A1 -F "$Q" "$out/asked.txt" | tail -1 | cut -c1-110)"
done
