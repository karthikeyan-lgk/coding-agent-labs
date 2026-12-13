"""Build the part-4 input files. Run: uv run --no-project --with reportlab --with python-docx python tools/make_fixtures.py"""
import csv
import json
from pathlib import Path

from docx import Document
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

F = Path(__file__).resolve().parent.parent / "fixtures"
F.mkdir(exist_ok=True)

TABLES = {
    "dues": [["Vessel", "Berth", "Days", "Fee (EUR)"],
             ["Kestrel", "B2", "3", "1,840.00"], ["Marlin Star", "A1", "5", "3,075.50"],
             ["Northern Wren", "C4", "2", "1,120.00"], ["Saltmarsh", "B1", "7", "4,301.25"],
             ["Tern", "A3", "1", "560.00"]],
    "traffic": [["Month", "Arrivals", "Departures"], ["January", "41", "39"], ["February", "36", "38"],
                ["March", "47", "44"]],
    "pilots": [["Pilot", "Jobs", "Hours"], ["A. Okafor", "18", "61.5"], ["L. Brandt", "22", "70.0"],
               ["M. Silva", "15", "48.5"], ["R. Haddad", "20", "66.0"]],
}


def pdf() -> None:
    st = getSampleStyleSheet()
    style = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)])
    story = [Paragraph("Port of Harwick: quarterly harbour report", st["Title"]),
             Paragraph("Harbour dues collected per vessel this quarter are listed below. Fees include the berth "
                       "surcharge and are shown in euros.", st["Normal"]), Spacer(1, 12),
             Table(TABLES["dues"], style=style), Spacer(1, 18),
             Paragraph("Traffic held steady across the quarter, with March the busiest month.", st["Normal"]),
             Spacer(1, 12), Table(TABLES["traffic"], style=style), PageBreak(),
             Paragraph("Pilotage", st["Heading2"]),
             Paragraph("Each pilot's jobs and hours on the water for the quarter:", st["Normal"]), Spacer(1, 12),
             Table(TABLES["pilots"], style=style)]
    SimpleDocTemplate(str(F / "harbour_report.pdf"), pagesize=A4).build(story)
    (F.parent / "tools" / "pdf_key.json").write_text(json.dumps(TABLES, indent=1))


def xlsx_data() -> None:
    rows = [["month", "revenue", "cost"], ["January", "18400", "12950"], ["February", "16250", "13100"],
            ["March", "21980", "14720"]]
    with (F / "q1.csv").open("w", newline="") as f:
        csv.writer(f).writerows(rows)


def docx() -> None:
    d = Document()
    d.add_heading("Berth Services Agreement", 1)
    d.add_paragraph("1. Parties. This agreement is between the Port of Harwick (the Port) and Tidewater Freight Ltd "
                    "(the Customer).")
    d.add_paragraph("2. Services. The Port provides a berth, mooring crew and fresh water for each vessel the "
                    "Customer brings into the harbour.")
    d.add_paragraph("3. Payment. The Customer pays each invoice within 30 days of the invoice date. Late payments "
                    "carry interest at 1% a month.")
    d.add_paragraph("4. Term. This agreement runs for one year from signature and renews unless either party gives "
                    "60 days' notice.")
    d.save(F / "berth_agreement.docx")


pdf()
xlsx_data()
docx()
print("ok", sorted(p.name for p in F.iterdir()))
