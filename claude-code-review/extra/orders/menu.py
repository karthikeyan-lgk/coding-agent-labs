"""Menu import. A manager sends a CSV file and it replaces the restaurant's menu. See docs/menu-import.md."""
import csv
import io
import re
import sqlite3
from dataclasses import dataclass
from decimal import Decimal

from orders import money

COLUMNS = ["name", "price", "category", "available"]
PRICE = re.compile(r"[0-9]{1,4}(\.[0-9]{2})?")
MAX_DISHES = 500


@dataclass(frozen=True)
class Dish:
    name: str
    price_cents: int
    category: str
    available: bool


def parse(text: str) -> tuple[list[Dish], list[str]]:
    """The dishes in the file, and one message for every line that is wrong. Line 1 is the header."""
    reader = csv.DictReader(io.StringIO(text.removeprefix("\ufeff")))  # Excel puts this mark at the start
    dishes, problems, names = [], [], set()
    try:
        if reader.fieldnames != COLUMNS:
            return [], [f"line 1: the columns must be {', '.join(COLUMNS)}"]
        for row in reader:
            dish = read_line(row)
            if isinstance(dish, str):
                problems.append(f"line {reader.line_num}: {dish}")
            elif dish.name.lower() in names:
                problems.append(f"line {reader.line_num}: {dish.name} is in the file twice")
            else:
                names.add(dish.name.lower())
                dishes.append(dish)
    except csv.Error as err:
        problems.append(f"line {reader.line_num}: {err}")
    if not dishes and not problems:
        problems.append("the file has no dishes")
    if len(dishes) > MAX_DISHES:
        problems.append(f"a menu can have {MAX_DISHES} dishes, this file has {len(dishes)}")
    return dishes, problems


def read_line(row: dict) -> Dish | str:
    """One line of the file as a dish, or what is wrong with it."""
    if None in row or None in row.values():
        return f"this line must have {len(COLUMNS)} columns"
    name, price, category = row["name"].strip(), row["price"].strip(), row["category"].strip()
    available = row["available"].strip().lower()
    if not name:
        return "the name is missing"
    if not PRICE.fullmatch(price):
        return "the price must look like 12.50"
    if available not in ("yes", "no"):
        return "available must be yes or no"
    return Dish(name, int(Decimal(price) * 100), category or "Other", available == "yes")


def replace(conn: sqlite3.Connection, restaurant_id: int, dishes: list[Dish]) -> None:
    """Swap the whole menu. The caller's transaction makes sure nobody sees half a menu."""
    conn.execute("DELETE FROM menu_items WHERE restaurant_id = ?", (restaurant_id,))
    conn.executemany(
        "INSERT INTO menu_items (restaurant_id, name, price_cents, category, available) VALUES (?, ?, ?, ?, ?)",
        [(restaurant_id, dish.name, dish.price_cents, dish.category, dish.available) for dish in dishes],
    )


def by_category(conn: sqlite3.Connection, restaurant_id: int) -> dict[str, list[dict]]:
    """The menu as the app shows it: categories and dishes in alphabetical order."""
    rows = conn.execute(
        "SELECT name, price_cents, category, available FROM menu_items WHERE restaurant_id = ?"
        " ORDER BY category COLLATE NOCASE, name COLLATE NOCASE",
        (restaurant_id,),
    )
    menu: dict[str, list[dict]] = {}
    for row in rows:
        dish = {"name": row["name"], "price": money.show(row["price_cents"]), "sold_out": not row["available"]}
        menu.setdefault(row["category"], []).append(dish)
    return menu
