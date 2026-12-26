#!/usr/bin/env python3
"""Is your Claude plan worth it? What your last 30 days of Claude Code would have cost at API prices, and how often a limit
stopped you. It reads the session files on this computer and nothing leaves it.

  python3 -I my_month.py                              # the last 30 days
  python3 -I my_month.py --without claude-desktop     # leave out a program that is signed in to another account
  python3 -I my_month.py --from 2026-11-27 --to 2026-12-25 --json out/my_month.json --root ~/.claude/projects --root ~/my-lab

It only uses times, model names, token counts and Claude Code's own limit notices. It never prints or saves a message, a folder
or a project name. Claude Code deletes old session files (after 30 days unless you change `cleanupPeriodDays`).

The number is a price tag, not a bill and not "savings": most people would do less if every request had a price.
Prices: https://platform.claude.com/docs/en/about-claude/pricing, read 25 Dec 2026, dollars per million tokens. Checked against
the cost Claude Code reports through OpenTelemetry (`claude_code.api_request`): 4,088 of 4,089 lab requests come out the same.
"""
import argparse, json, re, sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

#          input  write 5m  write 1h  read  output
PRICES = {
    "claude-opus-5-6":   (4, 5, 8, 0.20, 20), "claude-opus-5-5":   (4, 5, 8, 0.20, 20),
    "claude-sonnet-5-6": (2, 2.5, 4, 0.10, 10), "claude-sonnet-5-5": (2, 2.5, 4, 0.10, 10),
    "claude-haiku-5-5":  (0.10, 0.125, 0.20, 0.01, 0.50),
}
HAIKU_LONG = (0.50, 0.625, 1, 0.05, 2.50)      # Haiku 5.5, prompts over 100,000 tokens
KINDS = ("new input", "saving to the cache", "saving to the cache", "rereading the cache", "answers")
NOTICE = re.compile(r"(5-hour|session|weekly)[^·\n]*limit\s*·\s*resets ([^(\n]+)")
NOTE = "[Usage limit reached"      # what Claude Code writes into a chat when the limit runs out in the middle of an answer


def cost(model, fresh, write5m, write1h, read, output):
    """Dollars for one answer, split by KINDS."""
    price = HAIKU_LONG if model == "claude-haiku-5-5" and fresh + write5m + write1h + read > 100_000 else PRICES[model]
    return [p * n / 1e6 for p, n in zip(price, (fresh, write5m, write1h, read, output))]


def local(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()


def read(roots, since, until, without):
    """Each API answer once (a session file repeats an answer for every block of it, a resumed session copies old ones),
    every limit notice, and the models that have no price here."""
    answers, notices, unknown = {}, [], Counter()
    oldest = datetime.fromisoformat(since).replace(tzinfo=timezone.utc).timestamp()
    for path in (f for root in roots for f in root.expanduser().rglob("*.jsonl")):
        if path.stat().st_mtime < oldest: continue            # nothing was written to it in this period
        for line in path.open(errors="ignore"):
            if '"usage"' not in line and "<synthetic>" not in line and NOTE not in line: continue
            try: row = json.loads(line)
            except ValueError: continue          # the last line of a session that is still being written
            message, when, program = row.get("message"), row.get("timestamp") or "", row.get("entrypoint") or "?"
            if not isinstance(message, dict) or not since <= when < until or program in without: continue
            if row.get("type") == "user":
                said = message.get("content"); said = [said] if isinstance(said, str) else [b.get("text") or "" for b in said or [] if isinstance(b, dict)]
                if any(text.startswith(NOTE) for text in said): notices.append((when, "usage", ""))
            if row.get("type") != "assistant": continue
            if message.get("model") == "<synthetic>":
                text = " ".join(b.get("text", "") for b in message.get("content") or [] if isinstance(b, dict))
                if found := NOTICE.search(text): notices.append((when, found[1], found[2].strip()))
                continue
            u = message.get("usage")
            if not u: continue
            if message.get("model") not in PRICES: unknown[message.get("model")] += 1; continue
            if u.get("speed") not in (None, "standard") or u.get("inference_geo") not in (None, "", "global", "not_available"):
                sys.exit("an answer with another price (fast mode or US-only): add it to PRICES first")
            split = u.get("cache_creation") or {}
            hour = split.get("ephemeral_1h_input_tokens", 0)
            tokens = (u["input_tokens"], u["cache_creation_input_tokens"] - hour, hour, u["cache_read_input_tokens"], u["output_tokens"])
            old = answers.get(message["id"])          # by the answer's own id: a saved `--output-format stream-json` has no request id
            if old is None or sum(tokens) >= sum(old[4]): answers[message["id"]] = (when, program, message["model"], row.get("sessionId") or row.get("session_id"), tokens)
    return sorted(answers.values(), key=lambda a: a[0]), sorted(set(notices)), unknown


def stops(notices, answers):
    """One stop per limit that ran out: when, which one, when it was due to reset, and when the next answer really came."""
    out, seen = [], set()
    for when, limit, reset in sorted(notices, key=lambda n: (n[1] == "usage", n)):      # the notes last: they don't say which limit it was
        at = local(when)
        if limit == "usage" and any(abs(at - s["_at"]) < timedelta(hours=5) for s in out): continue      # that stop is here already
        try: clock = datetime.strptime(reset.replace(" ", "").lower(), "%I:%M%p" if ":" in reset else "%I%p")
        except ValueError: clock = None          # a date instead of a time
        due = None
        if clock:
            due = at.replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0)
            if due <= at: due += timedelta(days=1)
        key = (limit, due.isoformat() if due else reset)
        if key in seen: continue
        seen.add(key)
        after = next((local(a[0]) for a in answers if a[0] > when), None)
        out.append({"at": at.strftime("%Y-%m-%d %H:%M"), "limit": limit, "resets": due.strftime("%Y-%m-%d %H:%M") if due else reset,
                    "next_answer": after.strftime("%Y-%m-%d %H:%M") if after else None, "_due": due, "_at": at})
    return sorted(out, key=lambda s: s["_at"])


def windows(answers, five_hour_stops):
    """Five-hour windows (one opens with the first answer after the last one closed), split by how many sessions were working at
    the same time, which means: got an answer in the same five minutes."""
    out, ends = [], None
    for when, _, model, session, tokens in answers:
        at = local(when)
        if ends is None or at >= ends:
            out.append({"open": at, "usd": 0.0, "at_once": defaultdict(set)}); ends = at + timedelta(hours=5)
        out[-1]["usd"] += sum(cost(model, *tokens)); out[-1]["at_once"][int(at.timestamp()) // 300].add(session)
    groups = {"one or two sessions at a time": [], "three or more at some point": []}
    for w in out:
        w["stopped"] = any(w["open"] <= s + timedelta(minutes=1) and s < w["open"] + timedelta(hours=5) for s in five_hour_stops)
        w["at_once"] = max(len(s) for s in w["at_once"].values())
        groups["one or two sessions at a time" if w["at_once"] <= 2 else "three or more at some point"].append(w)
    each = [{**w, "open": w["open"].strftime("%Y-%m-%d %H:%M"), "usd": round(w["usd"], 2)} for w in out]
    return {k: {"windows": len(v), "stopped": sum(w["stopped"] for w in v), "dearest_usd": round(max((w["usd"] for w in v), default=0), 2)} for k, v in groups.items()}, each


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="first"); ap.add_argument("--to", dest="last"); ap.add_argument("--without", action="append", default=[])
    ap.add_argument("--plan", type=float, default=20, help="what your plan costs a month, in dollars")
    ap.add_argument("--root", type=Path, action="append", help="a folder with session files, can be repeated; default ~/.claude/projects")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    day = lambda s: datetime.fromisoformat(s).astimezone()
    end = (day(a.last) if a.last else datetime.now().astimezone()).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    start = day(a.first) if a.first else end - timedelta(days=30)
    stamp = lambda t: t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    answers, notices, unknown = read(a.root or [Path("~/.claude/projects")], stamp(start), stamp(end), a.without)
    if not answers: sys.exit("no Claude Code answers in this period")

    days, kinds, models, programs, sessions, spent = Counter(), Counter(), defaultdict(lambda: [0, 0.0]), Counter(), Counter(), []
    fresh = ([], [])                              # new tokens an answer had to read: a session's first answer, then its later ones
    for when, program, model, session, tokens in answers:
        parts = cost(model, *tokens); usd, at = sum(parts), local(when)
        fresh[session in sessions].append(sum(tokens[:3]))
        days[at.strftime("%Y-%m-%d")] += usd; programs[program] += usd; sessions[session] += usd; spent.append((at, usd))
        models[model][0] += 1; models[model][1] += usd
        for name, value in zip(KINDS, parts): kinds[name] += value
    middle = lambda values: sorted(values)[len(values) // 2]
    found = stops(notices, answers)
    split, each = windows(answers, [s["_at"] for s in found if s["limit"] != "weekly"])
    for s in found:                               # what the window or the week had used when the limit stopped it
        due, at = s.pop("_due"), s.pop("_at")
        s["sessions_in_the_15_minutes_before"] = len({x[3] for x in answers if at - timedelta(minutes=15) <= local(x[0]) <= at + timedelta(minutes=1)})
        opened = due - (timedelta(days=7) if s["limit"] == "weekly" else timedelta(hours=5)) if due else None
        s["used_usd"] = round(sum(v for t, v in spent if opened <= t <= at), 2) if opened else None
    total = sum(days.values())
    out = {
        "from": start.strftime("%Y-%m-%d"), "to": (end - timedelta(days=1)).strftime("%Y-%m-%d"), "days": (end - start).days, "days_used": len(days),
        "without": a.without, "usd": round(total, 2), "answers": len(answers), "sessions": len(sessions),
        "normal_day_usd": round(middle(days.values()), 2), "dearest_day_usd": round(max(days.values()), 2),
        "normal_session_usd": round(middle(sessions.values()), 2), "plan_usd": a.plan, "plan_paid_after_days": round(a.plan / middle(days.values()), 1),
        "by_kind_usd": {k: round(v, 2) for k, v in kinds.most_common()},
        "new_tokens_in_a_normal_answer": {"first of a session": middle(fresh[0]), "later": middle(fresh[1] or [0])},
        "by_model": {k: {"answers": n, "usd": round(v, 2)} for k, (n, v) in sorted(models.items(), key=lambda i: -i[1][1])},
        "by_program_usd": {k: round(v, 2) for k, v in programs.most_common()},
        "stops": found, "windows": split, "each_window": each, "by_day_usd": {k: round(v, 2) for k, v in sorted(days.items())},
    }
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True); a.json.write_text(json.dumps(out, indent=1) + "\n")
    clock = lambda s: datetime.strptime(s, "%Y-%m-%d %H:%M").strftime("%d %b %H:%M")
    print(f"{out['from']} to {out['to']}, used on {len(days)} of {out['days']} days")
    print(f"  at API prices         ${total:,.2f}   {len(answers):,} answers in {len(sessions):,} sessions")
    print(f"  a normal day          ${out['normal_day_usd']:.2f}   the dearest one ${out['dearest_day_usd']:.2f}")
    print(f"  a ${a.plan:g} plan is paid  after {out['plan_paid_after_days']} normal days")
    print("where the money goes")
    for name, value in kinds.most_common(): print(f"  {name:<21} {value / total:>4.0%}")
    print("new text in a normal answer")
    for name, count in out["new_tokens_in_a_normal_answer"].items(): print(f"  {name:<21} {count:,} tokens")
    print(f"stopped by a limit      {len(found)} times" if len(found) != 1 else "stopped by a limit      once")
    for s in found:
        busy, back = s["sessions_in_the_15_minutes_before"], s["resets"]
        print(f"  {clock(s['at'])}  {s['limit']:<7}  back {clock(back) if back[:2] == '20' else back or 'unknown':<12}  {busy} session{'s' * (busy != 1)} at work")
    print("five-hour windows")
    for name, g in split.items(): print(f"  {name:<30} {g['windows']:>3}   stopped in {g['stopped']}")
    if unknown: print("not counted, no price here:", ", ".join(f"{k} ({n} lines)" for k, n in unknown.items()))


if __name__ == "__main__":
    main()
