import re, zlib, sys
d = open(sys.argv[1], 'rb').read()
pages = []
for m in re.finditer(rb'stream\r?\n(.*?)endstream', d, re.S):
    try:
        raw = m.group(1).strip()
        if raw.endswith(b'~>'):
            import base64
            raw = base64.a85decode(raw[:-2], adobe=False)
        s = zlib.decompress(raw)
    except Exception:
        continue
    if b'Tj' not in s and b'TJ' not in s:
        continue
    t = []
    for a in re.finditer(rb'\[(.*?)\]\s*TJ|\((.*?)(?<!\\)\)\s*Tj', s, re.S):
        if a.group(1) is not None:
            t.append(b''.join(re.findall(rb'\((.*?)(?<!\\)\)', a.group(1), re.S)))
        else:
            t.append(a.group(2))
    pages.append(b' '.join(t).decode('latin1'))
print(len(pages), 'pages')
pat = re.compile(sys.argv[2], re.I)
for i, p in enumerate(pages, 1):
    for m in pat.finditer(p):
        print(i, '|', p[max(0, m.start() - 150):m.end() + 250].replace('\n', ' '))
