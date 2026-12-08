# Run N1, tool call 4: Claude Code's own script (cd logs && python3 -I - <<'E' ... E)
import json,collections
c=collections.Counter();first={}
for i,l in enumerate(open('app.log'),1):
    try:d=json.loads(l)
    except: c['bad']+=1; continue
    k=(d['service'],d['level'],d['msg'][:50]); c[k]+=1; first.setdefault(k,(i,d['ts']))
for k,v in sorted(c.items(),key=str): print(k,v,first.get(k))
