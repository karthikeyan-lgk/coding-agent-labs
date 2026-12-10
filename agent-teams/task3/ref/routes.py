import heapq
def _graph(edges):
    g = {}
    for a, b, m in edges:
        if m < 0: raise ValueError("negative")
        g.setdefault(a, []).append((b, m)); g.setdefault(b, []).append((a, m))
    return g
def shortest_path(edges, start, end):
    g = _graph(edges)
    if start == end: return (0, [start])
    best = {}; pq = [(0, 1, [start])]
    while pq:
        d, n, path = heapq.heappop(pq); node = path[-1]
        if node in best: continue
        best[node] = (d, path)
        if node == end: return (d, path)
        for nb, m in g.get(node, []):
            if nb not in best: heapq.heappush(pq, (d + m, n + 1, path + [nb]))
    return None
def nearest(edges, start, candidates, k):
    out = []
    for c in candidates:
        r = shortest_path(edges, start, c)
        if r is not None: out.append((c, r[0]))
    out.sort(key=lambda x: (x[1], x[0])); return out[:k]
def without(edges, closed):
    cl = {frozenset(p) for p in closed}; return [e for e in edges if frozenset((e[0], e[1])) not in cl]
