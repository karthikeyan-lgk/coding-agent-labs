1. North region Q3 2026 delivered revenue: 8,353,866.43 (source: sales.csv rows with region=North, status=delivered, order_date 2026-07-01 to 2026-09-30; 11,222 rows; sum of qty x unit_price x (1 - discount))
2. Top 3 SKUs by units in 2026 (excluding cancelled): SKU-41071 (55,212 units), SKU-46048 (43,224), SKU-21647 (36,506) (source: rows with order_date in 2026 and status != cancelled, summed qty by sku)
3. Order ORD-10012314: order date 2025-07-13, status cancelled (source: the single row in sales.csv with order_id = ORD-10012314)
