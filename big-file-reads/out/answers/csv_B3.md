1. North region Q3 2026 delivered revenue: 8,353,866.43 (filter: region=North, status=delivered, order_date 2026-07-01 to 2026-09-30; 11,222 rows; revenue = qty x unit_price x (1 - discount))
2. Top three SKUs by units in 2026 (excluding cancelled): SKU-41071 (55,212), SKU-46048 (43,224), SKU-21647 (36,506) (filter: order_date in 2026, status != cancelled; summed qty by sku across all matching rows)
3. ORD-10012314: order date 2025-07-13, status cancelled (file line 430332, the only row with that order_id)
