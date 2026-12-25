"""Opening hours, one entry per weekday, in the restaurant's own time. See docs/delivery-slots.md."""
import re
import sqlite3

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
HALF_HOUR = re.compile(r"([01][0-9]|2[0-3]):(00|30)")


def problem(week: dict) -> str | None:
    """What is wrong with the hours a manager sent, or None when they are fine.

    {"monday": ["11:00", "21:30"], "tuesday": null, ...}   null means closed
    """
    if sorted(week) != sorted(WEEKDAYS):
        return "send all seven days, with null for a day when you are closed"
    for day, times in week.items():
        if times is None:
            continue
        if not isinstance(times, list) or len(times) != 2:
            return f"{day}: send an opening time and a closing time"
        if not all(isinstance(moment, str) and HALF_HOUR.fullmatch(moment) for moment in times):
            return f"{day}: the times must look like 11:00 or 21:30"
        if times[0] >= times[1]:
            return f"{day}: the closing time must be later than the opening time"
    return None


def save(conn: sqlite3.Connection, restaurant_id: int, week: dict) -> None:
    """Replace the whole week. Delivery times that customers already have stay as they are."""
    conn.execute("DELETE FROM opening_hours WHERE restaurant_id = ?", (restaurant_id,))
    conn.executemany(
        "INSERT INTO opening_hours (restaurant_id, weekday, opens, closes) VALUES (?, ?, ?, ?)",
        [(restaurant_id, WEEKDAYS.index(day), *times) for day, times in week.items() if times is not None],
    )


def load(conn: sqlite3.Connection, restaurant_id: int) -> dict:
    """The week in the form that save() takes."""
    week = dict.fromkeys(WEEKDAYS)
    for row in conn.execute(
        "SELECT weekday, opens, closes FROM opening_hours WHERE restaurant_id = ?", (restaurant_id,)
    ):
        week[WEEKDAYS[row["weekday"]]] = [row["opens"], row["closes"]]
    return week
