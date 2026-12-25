# orders-service

The orders backend of a small food delivery app: order pages, cancellations, and the numbers for the finance team.

- Python 3.12 or later, standard library only. Run the tests with `python3 -m unittest`.
- Money is kept in whole cents. Times are stored in UTC.
- `orders/api.py` has one function per endpoint. Each one gets the `App` (`orders/app.py`) and the request.
