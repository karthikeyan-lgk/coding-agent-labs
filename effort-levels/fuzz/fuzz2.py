"""Random differential test: every task2 solution vs the reference (cross-checked by the brute oracle)."""
import importlib.util, json, os, random, signal, sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
SP = os.path.dirname(os.path.abspath(__file__)); A = os.path.join(SP, "..", "results", "solutions")
ORA = os.path.join(SP, "..", "hidden2", "oracle.py")
def load(path, name):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); sys.modules[name] = m; s.loader.exec_module(m); return m
ref = load(os.path.join(SP, "cronref2/cron_next.py"), "ref"); ora = load(ORA, "ora")
sols = {f"{lv}-{n}": load(f"{A}/opus-{lv}-{n}-task2.py", f"s_{lv}{n}") for lv in ["low","medium","high","xhigh","max"] for n in (1,2)}
class TO(Exception): pass
def _alarm(*a): raise TO()
signal.signal(signal.SIGALRM, _alarm)
def call(f, *a):
    signal.setitimer(signal.ITIMER_REAL, 2.0)
    try: return ("ok", [x.isoformat(timespec="minutes") + "|" + getattr(x.tzinfo, "key", str(x.tzinfo)) for x in f(*a)])
    except TO: return ("timeout", None)
    except ValueError: return ("ValueError", None)
    except Exception as e: return ("crash:" + type(e).__name__, None)
    finally: signal.setitimer(signal.ITIMER_REAL, 0)
R = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 7)
ZONES = ["UTC", "Europe/London", "America/New_York", "Australia/Lord_Howe", "Asia/Kolkata", "Pacific/Chatham", "America/Sao_Paulo", "Europe/Berlin", "Asia/Kathmandu", "America/St_Johns"]
DN = "SUN MON TUE WED THU FRI SAT".split(); MN = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
def item(lo, hi, names=None):
    k = R.random()
    v = lambda: (names[(R.randint(lo, hi) - (1 if names is MN else 0)) % len(names)] if names and R.random() < .3 else str(R.randint(lo, hi)))
    if k < .25: return "*" if R.random() < .5 else f"*/{R.randint(1, max(1,(hi-lo)//2))}"
    if k < .55: return v()
    a, b = sorted(R.sample(range(lo, hi + 1), 2))
    if k < .8: return f"{a}-{b}" + (f"/{R.randint(1,5)}" if R.random() < .3 else "")
    return f"{a}/{R.randint(1,10)}"
def field(lo, hi, names=None, extra=None):
    parts = [item(lo, hi, names) for _ in range(R.choice([1,1,1,2,3]))]
    if extra and R.random() < .35: parts[R.randrange(len(parts))] = extra()
    if "*" in parts and len(parts) > 1: parts = [p for p in parts if p != "*"] or ["*"]
    return ",".join(parts)
def dowx():
    d = R.choice([str(R.randint(0,7)), R.choice(DN), R.choice(DN).lower()])
    return d + "L" if R.random() < .5 else f"{d}#{R.randint(1,5)}"
def expr():
    mi = field(0, 59) if R.random() < .7 else str(R.randint(0,59))
    ho = field(0, 23) if R.random() < .7 else str(R.randint(0,23))
    dom = "*" if R.random() < .5 else field(1, 31, extra=lambda: "L")
    mo = "*" if R.random() < .6 else field(1, 12, MN)
    dow = "*" if R.random() < .5 else field(0, 7, DN, extra=dowx)
    return " ".join([mi, ho, dom, mo, dow])
N = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
diff = {k: [] for k in sols}; checked = 0; bad_ref = 0
for i in range(N):
    e = expr(); tz = R.choice(ZONES)
    st = datetime(R.randint(2026, 2030), R.randint(1, 12), R.randint(1, 28), R.randint(0, 23), R.randint(0, 59), tzinfo=ZoneInfo(R.choice(ZONES)))
    if R.random() < .3:   # aim near DST changes
        st = datetime(R.choice([2026, 2027]), R.choice([3, 4, 10, 11]), R.randint(1, 28), R.randint(0, 23), tzinfo=timezone.utc)
    r = call(ref.next_runs, e, st, 5, tz)
    if r[0] not in ("ok", "ValueError"): continue
    if r[0] == "ok" and i % 10 == 0:   # spot-check the reference against the brute-force oracle
        try:
            o = [x.astimezone(ZoneInfo(tz)).isoformat(timespec="minutes") for x in ora.next_runs(e, st, 5, tz)]
            if o != [x.split("|")[0] for x in r[1]] and "/1" not in e.replace("/1,",",/1"): bad_ref += 1; print("REF DISAGREES", e, st, tz, o, r[1]); continue
        except Exception: pass
    checked += 1
    amb = '/' in e.split(' ')[4]   # dow step that may reach 7: spec ambiguous, skip
    if amb: checked -= 1; continue
    for k, m in sols.items():
        g = call(m.next_runs, e, st, 5, tz)
        if g != r: diff[k].append((e, st.isoformat(), tz, r, g))
print("checked", checked, "ref-vs-oracle disagreements", bad_ref)
for k, v in diff.items(): print(f"{k:9} {len(v):4} differ" + ("" if not v else f"   e.g. {v[0][0]!r} {v[0][2]} start {v[0][1]}: ref {str(v[0][3])[:120]} got {str(v[0][4])[:120]}"))
json.dump({"seed": sys.argv[1] if len(sys.argv) > 1 else "7", "checked": checked, "round2": {k: len(v) for k, v in diff.items()}}, open(os.path.join(SP, "..", "results", "fuzz_counts.json"), "w"), indent=1)
json.dump({k: v[:30] for k, v in diff.items()}, open(os.path.join(SP, f"diff_{sys.argv[1] if len(sys.argv)>1 else 7}.json"), "w"), default=str, indent=1)
