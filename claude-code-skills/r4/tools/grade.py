"""Grade one part-4 run. Prints and returns a JSON verdict: pass (all checks), checks (each one), notes.

Run: uv run --no-project --with openpyxl python tools/grade.py <pdf|xlsx|docx> <workspace>
The checks are fixed before any run and tested against a reference answer (tools/reference.py).
"""
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def num(s: str):
    t = s.strip().replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None


def same(a: str, b: str) -> bool:
    na, nb = num(a), num(b)
    if nb is not None:
        return na is not None and abs(na - nb) < 1e-9 and "," not in a.strip()
    return a.strip().lower() == b.strip().lower()


def grade_pdf(ws: Path) -> dict:
    key = json.loads((HERE / "pdf_key.json").read_text())
    checks = {}
    for i, name in enumerate(["dues", "traffic", "pilots"], 1):
        f = ws / "tables" / f"table{i}.csv"
        want = [[c.replace(",", "") if num(c) is not None else c for c in r] for r in key[name]]
        if not f.exists():
            checks[f"table{i}"] = False
            continue
        got = [r for r in csv.reader(f.open(newline="")) if any(c.strip() for c in r)]
        checks[f"table{i}"] = len(got) == len(want) and all(
            len(g) == len(w) and all(same(x, y) for x, y in zip(g, w)) for g, w in zip(got, want))
    return checks


def recalc(path: Path) -> Path:
    """LibreOffice recalculates every formula on load and writes the values back."""
    out = Path(tempfile.mkdtemp())
    subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(out), str(path)],
                   capture_output=True, timeout=120)
    return out / path.name


def grade_xlsx(ws: Path) -> dict:
    import openpyxl
    f = ws / "budget.xlsx"
    if not f.exists():
        return {"file": False}
    checks = {"file": True}
    wf = openpyxl.load_workbook(f)
    if "Q1" not in wf.sheetnames or "Summary" not in wf.sheetnames:
        checks["sheets"] = False
        return checks
    checks["sheets"] = True
    vals = openpyxl.load_workbook(recalc(f), data_only=True)
    q, qv = wf["Q1"], vals["Q1"]
    head = [str(c.value or "").strip().lower() for c in q[1]]
    if head[:4] != ["month", "revenue", "cost", "profit"]:
        checks["header"] = False
        return checks
    checks["header"] = True
    want = {"january": (18400, 12950), "february": (16250, 13100), "march": (21980, 14720)}
    rows = {str(q.cell(r, 1).value or "").strip().lower(): r for r in range(2, q.max_row + 1)}
    ok_rows = ok_formula = True
    for m, (rev, cost) in want.items():
        r = rows.get(m)
        if not r:
            ok_rows = False
            continue
        ok_formula &= str(q.cell(r, 4).value).startswith("=")
        ok_rows &= qv.cell(r, 2).value == rev and qv.cell(r, 3).value == cost and qv.cell(r, 4).value == rev - cost
    checks["month_rows"], checks["profit_formulas"] = ok_rows, ok_formula
    t = rows.get("total")
    checks["total_formulas"] = bool(t) and all(str(q.cell(t, c).value).upper().startswith("=SUM") for c in (2, 3, 4))
    checks["total_values"] = bool(t) and [qv.cell(t, c).value for c in (2, 3, 4)] == [56630, 40770, 15860]
    s, sv = wf["Summary"], vals["Summary"]
    checks["summary_formulas"] = str(s["B1"].value).startswith("=") and str(s["B2"].value).startswith("=")
    b2 = sv["B2"].value
    checks["summary_values"] = sv["B1"].value == 15860 and isinstance(b2, (int, float)) and abs(b2 - 15860 / 56630) < 1e-6
    return checks


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def para_texts(xml: str, accept: bool) -> list[str]:
    """Each paragraph's text with tracked changes accepted (insertions kept, deletions dropped) or rejected."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml)
    out = []
    for p in root.iter(W + "p"):
        parts = []
        def walk(el, in_ins=False, in_del=False):
            tag = el.tag
            if tag == W + "ins":
                in_ins = True
            if tag == W + "del":
                in_del = True
            if tag == W + "t" and (accept and not in_del or not accept and not in_ins):
                parts.append(el.text or "")
            if tag == W + "delText" and not accept:
                parts.append(el.text or "")
            for ch in el:
                walk(ch, in_ins, in_del)
        walk(p)
        out.append("".join(parts))
    return [t for t in out if t.strip()]


def grade_docx(ws: Path) -> dict:
    f = ws / "berth_agreement.docx"
    orig = HERE.parent / "fixtures" / "berth_agreement.docx"
    if not f.exists():
        return {"file": False}
    z = zipfile.ZipFile(f)
    doc = z.read("word/document.xml").decode()
    before = para_texts(zipfile.ZipFile(orig).read("word/document.xml").decode(), accept=True)
    accepted, rejected = para_texts(doc, accept=True), para_texts(doc, accept=False)
    want = [t.replace("within 30 days", "within 45 days") if t.startswith("3.") else t for t in before]
    checks = {"file": True}
    checks["tracked_del_30"] = bool(re.search(r"<w:del\b[^>]*>.*?<w:delText[^>]*>[^<]*30[^<]*</w:delText>", doc, re.S))
    checks["tracked_ins_45"] = bool(re.search(r"<w:ins\b[^>]*>.*?<w:t[^>]*>[^<]*45[^<]*</w:t>", doc, re.S))
    checks["accept_reads_45"] = accepted == want
    checks["reject_reads_original"] = rejected == before
    names = z.namelist()
    com = z.read("word/comments.xml").decode() if "word/comments.xml" in names else ""
    checks["comment_text"] = "Changed per finance, 12-10" in re.sub(r"<[^>]+>", "", com)
    checks["comment_anchored"] = "commentReference" in doc
    rels = z.read("word/_rels/document.xml.rels").decode() if "word/_rels/document.xml.rels" in names else ""
    types = z.read("[Content_Types].xml").decode()
    checks["comment_registered"] = "comments.xml" in rels and "comments.xml" in types   # else Word won't show it
    return checks


def main() -> None:
    task, ws = sys.argv[1], Path(sys.argv[2])
    checks = {"pdf": grade_pdf, "xlsx": grade_xlsx, "docx": grade_docx}[task](ws)
    verdict = {"task": task, "pass": all(checks.values()), "checks": checks}
    print(json.dumps(verdict))


if __name__ == "__main__":
    main()
