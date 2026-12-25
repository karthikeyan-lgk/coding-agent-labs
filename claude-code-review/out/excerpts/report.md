10 findings (1 security):

1. `orders/refunds.py:83`: Customers are paid 100 times the refund they are due. `pay_out` passes `refund.total_cents` to `gateway.refund`, which expects a dollar amount; `cancel_order` converts it correctly. Fix: pass `money.to_dollars(refund.total_cents)` and assert the amount sent to the bank in a test.

   Failure scenario: A customer asks for 1250 cents on a $42.00 order. The total is 1312 cents, so the gateway receives amount "1312" and is asked to refund $1,312.00 instead of $13.12.

2. Security `orders/api.py:77`: Anyone can trigger a refund on another customer's order. `request_refund` never compares the order's `customer_id` with `request.user_id`, unlike `order_page` and `cancel_order`. Fix: pass the user id into `refunds.request` and raise `NotFound` when it does not match the order.

   Failure scenario: User 8, or a request with user_id None, POSTs to /orders/1/refunds for an order owned by user 7. The refund is accepted and paid out, and the response shows its details.

3. `orders/refunds.py:87`: A refund the bank declined is recorded as paid, and the customer is told the money is on its way. The `except GatewayDeclined` branch in `pay_out` only logs, then falls through to `finish_refund` and the push message. Fix: in that branch, set the refund status to "declined" in a transaction, then raise `RefundRefused` or return the declined refund.

   Failure scenario: The gateway replies with status "declined". The refund becomes "paid", the order's `refunded_cents` goes up, and the customer gets a push saying the money is coming, though none moved.

4. `orders/refunds.py:43`: The refunds of one order can add up to more than the customer paid. `check` compares only with `order.refunded_cents`, which grows when a refund is paid, so waiting and pending refunds are ignored. `decide` does not check again either. Fix: subtract the sum of all non-declined refunds for the order, read in the same transaction.

   Failure scenario: On an order with $100 of food, a customer asks for $60 twice. If each request waits for a manager, both pass `check`, and approving both refunds $120 plus fees. Two concurrent requests, or a retry after a no-answer pending refund, do the same.

5. `orders/refunds.py:24`: Large refunds and late refunds are paid without a manager's decision. `needs_manager` joins the two conditions with `and`, but the policy requires a manager when either one is true. Fix: use `or`, and test each condition alone.

   Failure scenario: A customer asks for $90 of food back one hour after delivery, or $10 back 30 hours after delivery. Both are paid out at once instead of waiting for the manager.

6. `orders/refunds.py:60`: Managers are never told that a refund needs their decision. `Notifier.manager` is an async function, but `request` calls it without `await`, so the coroutine never runs. Fix: `await` it or pass it to `app.in_background(...)`, and assert the message in a test.

   Failure scenario: A refund that needs a manager is saved as "waiting". Python only warns that the coroutine was never awaited, no message is sent, and the refund sits undecided.

7. `orders/reports.py:10`: An order disappears from daily sales as soon as any part of it is refunded. `daily_sales` counts only orders with status 'delivered', but the new `finish_refund` changes the status to 'partly_refunded' or 'refunded'. Fix: include those statuses in the query, which already subtracts `refunded_cents`.

   Failure scenario: A $42.00 order gets a $13.12 refund. Sales for that day should include $28.88 for it, but the report includes $0.

8. `orders/api.py:95`: A few rejected refund-history requests can take the whole service down. `refund_history` acquires a connection but releases it only on the success path, so the 404 return, an unknown restaurant or a query error leaks it. Fix: use `async with app.pool.transaction() as conn`, or release in a `finally`.

   Failure scenario: Five requests for another restaurant's refunds, or for a restaurant that does not exist, use up the pool of 5 connections. Every later request on any endpoint then fails with `PoolTimeout` after 3 seconds.

9. `orders/store.py:85`: The first page of the refund history leaves out the first 20 refunds. `refund_page` numbers pages from 1 but uses `page * size` as the offset, so page 1 starts at row 21. Fix: use `(page - 1) * size`, and test the history with rows in it.

   Failure scenario: A restaurant has 5 refunds and its manager opens page 1. The offset is 20, so the list is empty, and page 0 is rejected, so those refunds can never be seen.

10. `orders/refunds.py:55`: The daily refund limit resets at the wrong time for restaurants outside UTC. `request` uses `now.date()`, the UTC day, for both the limit check and the stored `business_day`, but the policy says the restaurant's own calendar day. Fix: use `clock.local_day(now, restaurant.tz)`.

    Failure scenario: A New York restaurant reaches its limit at 18:00 local time in November. At 19:00 local time the UTC date changes, so the limit starts again from zero and more refunds are paid that same evening.
