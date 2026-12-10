import re
class QueryError(ValueError):
    pass
TOK = re.compile(r"\s*(?:(?P<num>-?\d+(?:\.\d+)?)|(?P<str>'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\")|(?P<op>==|!=|<=|>=|<|>|~)|(?P<p>[()\[\],])|(?P<name>[A-Za-z_][A-Za-z0-9_.]*))")
MISSING = object()
def _lex(t):
    pos, out = 0, []
    while True:
        while pos < len(t) and t[pos].isspace(): pos += 1
        if pos >= len(t): break
        m = TOK.match(t, pos)
        if not m or m.end() == pos: raise QueryError(f"bad token at {pos}")
        k = m.lastgroup; v = m.group(k)
        if k == "str": v = re.sub(r"\\(.)", r"\1", v[1:-1], flags=re.S)
        elif k == "num": v = float(v) if "." in v else int(v)
        out.append((k, v)); pos = m.end()
    return out
class _P:
    def __init__(s, toks): s.t, s.i = toks, 0
    def peek(s): return s.t[s.i] if s.i < len(s.t) else (None, None)
    def take(s): tk = s.peek(); s.i += 1; return tk
    def kw(s, w):
        if s.peek() == ("name", w): s.i += 1; return True
        return False
    def expr(s):
        l = s.andx()
        while s.kw("or"): r = s.andx(); l = (lambda a, b: lambda row: a(row) or b(row))(l, r)
        return l
    def andx(s):
        l = s.notx()
        while s.kw("and"): r = s.notx(); l = (lambda a, b: lambda row: a(row) and b(row))(l, r)
        return l
    def notx(s):
        if s.kw("not"): f = s.notx(); return lambda row: not f(row)
        return s.atom()
    def lit(s):
        k, v = s.take()
        if k in ("num", "str"): return v
        if k == "name" and v in ("true", "false", "null"): return {"true": True, "false": False, "null": None}[v]
        raise QueryError("literal expected")
    def atom(s):
        k, v = s.peek()
        if (k, v) == ("p", "("):
            s.take(); e = s.expr()
            if s.take() != ("p", ")"): raise QueryError(") expected")
            return e
        if k != "name" or v in ("and", "or", "not", "in", "true", "false", "null"): raise QueryError("field expected")
        s.take(); field = v
        if s.kw("in"):
            if s.take() != ("p", "["): raise QueryError("[ expected")
            vals = [s.lit()]
            while s.peek() == ("p", ","): s.take(); vals.append(s.lit())
            if s.take() != ("p", "]"): raise QueryError("] expected")
            return lambda row: any(_eq(_get(row, field), x) for x in vals)
        k, op = s.take()
        if k != "op": raise QueryError("operator expected")
        val = s.lit()
        return lambda row: _cmp(_get(row, field), op, val)
def _get(row, field):
    cur = row
    for part in field.split("."):
        if not isinstance(cur, dict) or part not in cur: return MISSING
        cur = cur[part]
    return cur
def _num(x): return isinstance(x, (int, float)) and not isinstance(x, bool)
def _eq(a, b):
    if a is MISSING: return False
    if isinstance(a, bool) or isinstance(b, bool): return isinstance(a, bool) and isinstance(b, bool) and a == b
    if a is None or b is None: return a is None and b is None
    if _num(a) and _num(b): return a == b
    if isinstance(a, str) and isinstance(b, str): return a == b
    return False
def _cmp(a, op, b):
    if a is MISSING:
        if b is None and op == "==": return True
        return False
    if op == "==": return _eq(a, b)
    if op == "!=": return not _eq(a, b)
    if op == "~": return isinstance(a, str) and isinstance(b, str) and b in a
    if (_num(a) and _num(b)) or (isinstance(a, str) and isinstance(b, str)):
        return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]
    return False
def compile_query(text):
    p = _P(_lex(text)); f = p.expr()
    if p.i != len(p.t): raise QueryError("trailing input")
    return f
def select(rows, text):
    f = compile_query(text); return [r for r in rows if f(r)]
