# Delivery slots and opening hours

How `orders/slots.py` and `orders/hours.py` work. Agreed with the restaurants.

- A slot is 30 minutes long. A restaurant takes four orders per slot.
- The kitchen needs 45 minutes before a slot starts, so the app hides slots that start sooner.
- A customer can choose a slot up to two weeks ahead, and can move it as long as the order is not delivered.
- A cancelled order gives its place back.
- Opening hours are in the restaurant's own time, one entry per weekday, and start and end on the hour or half hour.
  They end on the same day. Restaurants that close after midnight enter 23:30.
- When a restaurant changes its hours, times that customers already chose stay valid. The restaurant calls them if
  that is a problem.
- Everything in the database and in the API is in UTC. Only the kitchen screen shows local time.
