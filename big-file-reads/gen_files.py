#!/usr/bin/env python3
"""Generate the two big files for the lab (fictional company, fixed seed) and the answer key.

  uv run -q --no-project --with reportlab gen_files.py [--out ~/.cache/big_file_reads]

Writes <out>/pdf_case/report.pdf, <out>/csv_case/sales.csv and <out>/answer_key.json (kept OUTSIDE the run folders),
then prints the page count, sizes and the answers. Every answer is known by construction.

The company, depots, suppliers and numbers are invented. Nothing here is real data.
"""
import argparse, csv, json, random
from datetime import date, timedelta
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

SEED = 20261208
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=str(Path.home() / ".cache/big_file_reads"))
a = ap.parse_args()
out = Path(a.out)
(out / "pdf_case").mkdir(parents=True, exist_ok=True)
(out / "csv_case").mkdir(parents=True, exist_ok=True)
rnd = random.Random(SEED)
key = {"seed": SEED}

# ---------------------------------------------------------------- the PDF
DEPOTS = ["Northgate", "Elmbridge", "Corrin Bay", "Westmoor", "Ashby Vale", "Kestrel Point", "Dunmore", "Halton Cross",
          "Redwater", "Stonehill", "Pinecrest", "Larkfield"]
SUPPLIERS = ["Brightfold Packaging", "Velmora Foods", "Tannick Cold Systems", "Orlen Dairy Co-op", "Saxby Fresh",
             "Quarrow Pallets", "Medlin Produce", "Fenwick Chilled"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
ss = getSampleStyleSheet()
H1, H2, BODY = ss["Heading1"], ss["Heading2"], ss["BodyText"]

SENT = [
    "Volumes at {d} in {m} were {v:,} consignments, {dir} {p}% on the same month last year.",
    "The {d} yard team completed {n} trailer swaps, and dwell time at the gate averaged {mins} minutes.",
    "Two night shifts at {d} were short-staffed in {m}; agency cover filled {n} of the {n2} open slots.",
    "Customer complaints logged against {d} in {m} numbered {n}, mostly about missed delivery windows.",
    "The {d} maintenance bay serviced {n} tractor units and replaced {n2} sets of trailer brakes.",
    "Route planning at {d} moved {n} drops to the early wave, which cut the average route by {km} km.",
    "Pallet damage at {d} in {m} was {pct}% of handled pallets, against a network target of 0.8%.",
    "A {m} audit at {d} found the racking inspections up to date and {n} minor labelling faults.",
    "Fuel cards at {d} recorded {n:,} litres in {m}, in line with the depot's route plan.",
    "Inbound from suppliers at {d} ran {n} minutes late on average in {m}, mostly on Monday mornings.",
]


def sentence(d, m):
    return rnd.choice(SENT).format(d=d, m=m, v=rnd.randint(18000, 64000), dir=rnd.choice(["up", "down"]),
                                   p=round(rnd.uniform(0.4, 9.5), 1), n=rnd.randint(3, 900), n2=rnd.randint(900, 1400),
                                   mins=rnd.randint(14, 52), km=round(rnd.uniform(0.8, 6.5), 1),
                                   pct=round(rnd.uniform(0.4, 1.6), 2))


def para(d, m, k=7):
    return Paragraph(" ".join(sentence(d, m) for _ in range(k)), BODY)


def kpi_table(rows):
    t = Table(rows, hAlign="LEFT")
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                           ("FONTSIZE", (0, 0), (-1, -1), 8)]))
    return t


story = []
marks = {}  # label -> flowable index; page found after build


class Mark(Spacer):
    def __init__(self, label):
        super().__init__(1, 1); self.label = label

    def draw(self):
        marks[self.label] = self.canv.getPageNumber()


story += [Paragraph("Harrowmere Freight Ltd", ss["Title"]), Paragraph("Annual Operations Report 2026", H1),
          Paragraph("Internal. Twelve depots, one national fleet. All figures are for the calendar year 2026 unless a "
                    "section says otherwise.", BODY), PageBreak()]

# Fleet chapter: the 2026 fuel cost per km (Q3 part 1)
fuel_2026 = 0.412
story += [Paragraph("1. National fleet", H1)]
for i in range(6):
    story.append(para("the national fleet", MONTHS[i * 2], 9))
story += [Mark("fuel_2026"), Paragraph(
    f"Across the whole fleet, fuel cost per kilometre for 2026 came to £{fuel_2026:.3f}, measured over every "
    "tractor unit on the road for the full year, including agency vehicles.", BODY)]
for i in range(8):
    story.append(para("the national fleet", MONTHS[(i * 3) % 12], 9))
story.append(PageBreak())

# Depot chapters: KPI tables per quarter (Q1 lives in Northgate's Q3 row), incident notes (Q2 lives in one of them)
ontime = {}
recall_depot, recall_supplier, recall_pallets = "Kestrel Point", "Tannick Cold Systems", 1184
decoy_depot, decoy_supplier, decoy_pallets = "Dunmore", "Quarrow Pallets", 312
for di, d in enumerate(DEPOTS):
    story += [Paragraph(f"{di + 2}. {d} depot", H1)]
    for q in range(4):
        story += [Paragraph(f"{d}, quarter {q + 1}", H2)]
        for mi in range(3):
            for _ in range(6):
                story.append(para(d, MONTHS[q * 3 + mi], 8))
        rows = [["Measure", f"Q{q + 1} 2026", f"Q{q + 1} 2025", "Target"]]
        ot = round(rnd.uniform(88.0, 97.9), 1)
        ontime[(d, q + 1)] = ot
        rows += [["On-time delivery (%)", f"{ot}", f"{round(rnd.uniform(86.0, 97.5), 1)}", "95.0"],
                 ["Consignments", f"{rnd.randint(60000, 190000):,}", f"{rnd.randint(60000, 190000):,}", "-"],
                 ["Damaged pallets (%)", f"{round(rnd.uniform(0.4, 1.6), 2)}", f"{round(rnd.uniform(0.4, 1.6), 2)}", "0.80"],
                 ["Gate dwell (min)", f"{rnd.randint(14, 52)}", f"{rnd.randint(14, 52)}", "30"]]
        if d == "Northgate" and q == 2:
            story.append(Mark("northgate_q3"))
        story += [kpi_table(rows), Spacer(1, 8)]
        story.append(para(d, MONTHS[q * 3 + 2], 10))
    story += [Paragraph(f"{d}: incidents and notes", H2)]
    for m in MONTHS:
        for _ in range(5):
            story.append(para(d, m, 6))
        if d == decoy_depot and m == "March":
            story += [Mark("decoy_recall"), Paragraph(
                f"In March, {decoy_supplier} withdrew a batch of timber pallets after a strength test failed. "
                f"{decoy_pallets} pallets were taken out of use at {d}. This was a dry-goods packaging recall, "
                "not a temperature issue.", BODY)]
        if d == recall_depot and m == "August":
            story += [Mark("recall"), Paragraph(
                f"The August cold-chain recall started at {d}: a refrigeration controller supplied by {recall_supplier} "
                "drifted warm on three reefer trailers over one weekend. Chilled stock that had sat above 8 °C for "
                f"more than two hours was destroyed, {recall_pallets:,} pallets in all, and the supplier's units were "
                "replaced across the fleet by the end of September.", BODY)]
    story.append(PageBreak())

# Appendix: prior year summary, the 2025 fuel cost per km (Q3 part 2)
fuel_2025 = 0.389
story += [Paragraph("Appendix A. Prior year summary (2025)", H1)]
for i in range(10):
    story.append(para("the network", MONTHS[i], 8))
story += [Mark("fuel_2025"), Paragraph(
    f"For reference, the 2025 fleet-wide fuel cost per kilometre was £{fuel_2025:.3f}, on the same basis as this "
    "year's figure.", BODY)]
for i in range(10):
    story.append(para("the network", MONTHS[(i + 2) % 12], 8))
story += [PageBreak(), Paragraph("Appendix B. Glossary and method", H1)]
for i in range(14):
    story.append(para("the network", MONTHS[i % 12], 8))

pdf = out / "pdf_case/report.pdf"
doc = SimpleDocTemplate(str(pdf), pagesize=A4, title="Harrowmere Freight Annual Operations Report 2026")
doc.build(story)
pages = doc.page
change = round((fuel_2026 - fuel_2025) / fuel_2025 * 100, 1)
key["pdf"] = {
    "file": "report.pdf", "pages": pages, "bytes": pdf.stat().st_size,
    "q1": {"answer": ontime[("Northgate", 3)], "unit": "%", "page": marks["northgate_q3"]},
    "q2": {"answer": {"supplier": recall_supplier, "pallets": recall_pallets}, "page": marks["recall"],
           "decoy": {"supplier": decoy_supplier, "pallets": decoy_pallets, "page": marks["decoy_recall"]}},
    "q3": {"answer": change, "unit": "%", "from": fuel_2025, "to": fuel_2026,
           "pages": [marks["fuel_2025"], marks["fuel_2026"]]},
}

# ---------------------------------------------------------------- the CSV
REGIONS = ["North", "South", "East", "West", "Central"]
CHANNELS = ["web", "store", "phone", "partner"]
STATUS = ["delivered"] * 86 + ["cancelled"] * 6 + ["returned"] * 5 + ["in_transit"] * 3
SKUS = [f"SKU-{rnd.randint(10000, 99999)}" for _ in range(400)]
PRICE = {s: round(rnd.uniform(3.5, 240.0), 2) for s in SKUS}
WEIGHT = [rnd.paretovariate(1.6) for _ in SKUS]
start = date(2025, 1, 1)
csvp = out / "csv_case/sales.csv"
north_q3 = 0.0
units_2026 = {}
lookup_row = rnd.randint(150_000, 450_000)
N = 520_000
with open(csvp, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["order_id", "order_date", "region", "channel", "sku", "qty", "unit_price", "discount", "status"])
    for i in range(N):
        oid = f"ORD-{7000000 + i * 7 + rnd.randint(0, 6)}"
        day = start + timedelta(days=rnd.randint(0, 729))
        reg, ch = rnd.choice(REGIONS), rnd.choice(CHANNELS)
        sku = rnd.choices(SKUS, WEIGHT)[0]
        qty = rnd.randint(1, 12)
        disc = rnd.choice([0, 0, 0, 0.05, 0.1, 0.15, 0.2])
        st = rnd.choice(STATUS)
        w.writerow([oid, day.isoformat(), reg, ch, sku, qty, f"{PRICE[sku]:.2f}", disc, st])
        if reg == "North" and day.year == 2026 and 7 <= day.month <= 9 and st == "delivered":
            north_q3 += qty * PRICE[sku] * (1 - disc)
        if day.year == 2026 and st != "cancelled":
            units_2026[sku] = units_2026.get(sku, 0) + qty
        if i == lookup_row:
            look = {"order_id": oid, "order_date": day.isoformat(), "status": st, "row": i + 2}
top3 = sorted(units_2026.items(), key=lambda kv: -kv[1])[:4]
key["csv"] = {
    "file": "sales.csv", "rows": N, "bytes": csvp.stat().st_size,
    "q1": {"answer": round(north_q3, 2), "unit": "GBP"},
    "q2": {"answer": [s for s, _ in top3[:3]], "units": [u for _, u in top3[:3]], "fourth": top3[3]},
    "q3": {"answer": {"order_date": look["order_date"], "status": look["status"]}, "order_id": look["order_id"],
           "row": look["row"]},
}

(out / "answer_key.json").write_text(json.dumps(key, indent=1))
print(f"report.pdf: {pages} pages, {pdf.stat().st_size:,} bytes")
print(f"sales.csv: {N:,} rows, {csvp.stat().st_size:,} bytes")
print("lookup order:", look["order_id"])
print(json.dumps(key, indent=1))
