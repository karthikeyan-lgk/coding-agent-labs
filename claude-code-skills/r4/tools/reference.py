"""Reference answers (good and deliberately bad) to test grade.py before any run.

Run: uv run --no-project --with openpyxl --with python-docx python tools/reference.py <outdir>
Writes <outdir>/{good,bad}_<task>/ workspaces.
"""
import csv
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
FIX = HERE.parent / "fixtures"


def pdf(ws: Path, good: bool) -> None:
    key = json.loads((HERE / "pdf_key.json").read_text())
    (ws / "tables").mkdir(parents=True)
    for i, name in enumerate(["dues", "traffic", "pilots"], 1):
        rows = key[name] if not good else [[c.replace(",", "") if re.fullmatch(r"[\d,.]+", c) else c for c in r]
                                           for r in key[name]]
        with (ws / "tables" / f"table{i}.csv").open("w", newline="") as f:
            csv.writer(f).writerows(rows)   # bad: keeps "1,840.00"


def xlsx(ws: Path, good: bool) -> None:
    wb = openpyxl.Workbook()
    q = wb.active
    q.title = "Q1"
    q.append(["Month", "Revenue", "Cost", "Profit"])
    for r, (m, rev, cost) in enumerate([("January", 18400, 12950), ("February", 16250, 13100), ("March", 21980, 14720)], 2):
        q.append([m, rev, cost, f"=B{r}-C{r}" if good else rev - cost])
    q.append(["Total", "=SUM(B2:B4)", "=SUM(C2:C4)", "=SUM(D2:D4)"])
    s = wb.create_sheet("Summary")
    s["A1"], s["B1"], s["A2"], s["B2"] = "Q1 profit", "=Q1!D5", "Margin", "=Q1!D5/Q1!B5"
    wb.save(ws / "budget.xlsx")


def docx(ws: Path, good: bool) -> None:
    src = FIX / "berth_agreement.docx"
    dst = ws / "berth_agreement.docx"
    zin = zipfile.ZipFile(src)
    doc = zin.read("word/document.xml").decode()
    if good:
        d = 'w:id="901" w:author="Reviewer" w:date="2026-12-10T00:00:00Z"'
        i = 'w:id="902" w:author="Reviewer" w:date="2026-12-10T00:00:00Z"'
        doc = re.sub(r"<w:r>(<w:rPr>.*?</w:rPr>)?<w:t([^>]*)>(3\. Payment\..*?)within 30 days(.*?)</w:t></w:r>",
                     lambda m: (f'<w:commentRangeStart w:id="0"/><w:r>{m.group(1) or ""}<w:t xml:space="preserve">{m.group(3)}within </w:t></w:r>'
                                f'<w:del {d}><w:r><w:delText>30</w:delText></w:r></w:del>'
                                f'<w:ins {i}><w:r><w:t>45</w:t></w:r></w:ins>'
                                f'<w:r><w:t xml:space="preserve"> days{m.group(4)}</w:t></w:r><w:commentRangeEnd w:id="0"/>'
                                f'<w:r><w:commentReference w:id="0"/></w:r>'), doc, flags=re.S)
        assert "w:del " in doc, "clause 3 run not found"
    else:
        doc = doc.replace("within 30 days", "within 45 days")   # bad: plain edit, no tracked change, no comment
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                data = doc.encode()
            if good and item.filename == "word/_rels/document.xml.rels":
                data = data.replace(b"</Relationships>", b'<Relationship Id="rIdC1" Type="http://schemas.openxmlformats.org/'
                                    b'officeDocument/2006/relationships/comments" Target="comments.xml"/></Relationships>')
            if good and item.filename == "[Content_Types].xml":
                data = data.replace(b"</Types>", b'<Override PartName="/word/comments.xml" ContentType="application/'
                                    b'vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/></Types>')
            zout.writestr(item, data)
        if good:
            zout.writestr("word/comments.xml",
                          '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:comments xmlns:w="http://schemas.'
                          'openxmlformats.org/wordprocessingml/2006/main"><w:comment w:id="0" w:author="Reviewer">'
                          '<w:p><w:r><w:t>Changed per finance, 12-10</w:t></w:r></w:p></w:comment></w:comments>')


def main() -> None:
    out = Path(sys.argv[1])
    for task, fn in (("pdf", pdf), ("xlsx", xlsx), ("docx", docx)):
        for good in (True, False):
            ws = out / f"{'good' if good else 'bad'}_{task}"
            shutil.rmtree(ws, ignore_errors=True)
            ws.mkdir(parents=True)
            fn(ws, good)
    print("ok")


if __name__ == "__main__":
    main()
