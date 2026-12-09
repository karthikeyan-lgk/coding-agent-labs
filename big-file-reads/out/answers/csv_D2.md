1. North region, Q3 2026 delivered revenue: **8,353,866.43** — from sales.csv rows with region=North, status=delivered, order_date 2026-07-01 to 2026-09-30 (11,222 rows), summing qty x unit_price x (1 - discount).
2. Top 3 SKUs by units in 2026 (excluding cancelled): **SKU-41071 (55,212), SKU-46048 (43,224), SKU-21647 (36,506)** — from rows with order_date in 2026 and status != cancelled, summing qty per SKU.
3. Order ORD-10012314: **order date 2025-07-13, status cancelled** — from the single row in sales.csv with order_id ORD-10012314.
