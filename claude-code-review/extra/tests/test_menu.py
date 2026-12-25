from orders import menu
from orders.api import Request, handle
from tests.helpers import AppTest

GOOD = """name,price,category,available
Tomato soup,6.50,Starters,yes
"Pasta, large",14.00,Mains,yes
Ice cream,5,,no
"""


class MenuTests(AppTest):
    async def send(self, text, staff_of=1):
        request = Request({"restaurant_id": "1"}, staff_of=staff_of, body={"csv": text})
        return await handle(self.app, "PUT /restaurants/{restaurant_id}/menu", request)

    async def show(self):
        return (await handle(self.app, "GET /restaurants/{restaurant_id}/menu", Request({"restaurant_id": "1"}))).body

    async def test_the_menu_as_the_app_shows_it(self):
        reply = await self.send(GOOD)
        self.assertEqual((reply.status, reply.body), (200, {"dishes": 3}))
        self.assertEqual(await self.show(), {"menu": {
            "Mains": [{"name": "Pasta, large", "price": "$14.00", "sold_out": False}],
            "Other": [{"name": "Ice cream", "price": "$5.00", "sold_out": True}],
            "Starters": [{"name": "Tomato soup", "price": "$6.50", "sold_out": False}],
        }})

    async def test_a_new_file_replaces_the_old_menu(self):
        await self.send(GOOD)
        await self.send("name,price,category,available\nSalad,9.25,Mains,yes\n")
        self.assertEqual(list((await self.show())["menu"]), ["Mains"])

    async def test_one_wrong_line_keeps_the_old_menu(self):
        await self.send(GOOD)
        reply = await self.send("name,price,category,available\nSalad,9.25,Mains,yes\nRice,3.5,Mains,yes\n")
        self.assertEqual(reply.status, 400)
        self.assertEqual(reply.body["problems"], ["line 3: the price must look like 12.50"])
        self.assertIn("Starters", (await self.show())["menu"])

    async def test_what_can_be_wrong_with_a_line(self):
        head = "name,price,category,available\n"
        for line, problem in (
            (" ,4.00,Mains,yes", "the name is missing"),
            ("Rice,-4.00,Mains,yes", "the price must look like 12.50"),
            ("Rice,4.00,Mains,maybe", "available must be yes or no"),
            ("Rice,4.00,Mains", "this line must have 4 columns"),
            ("Rice,4.00,Mains,yes,hot", "this line must have 4 columns"),
        ):
            self.assertEqual(menu.parse(head + line), ([], [f"line 2: {problem}"]))
        twice = menu.parse(head + "Rice,4.00,Mains,yes\nRICE,5.00,Mains,yes\n")
        self.assertEqual(twice[1], ["line 3: RICE is in the file twice"])

    async def test_files_from_a_spreadsheet(self):
        text = "\ufeffname,price,category,available\r\nRice,4.10,Mains,YES\r\n"
        self.assertEqual(menu.parse(text), ([menu.Dish("Rice", 410, "Mains", True)], []))

    async def test_files_that_are_no_menu(self):
        self.assertEqual(menu.parse("")[1], ["line 1: the columns must be name, price, category, available"])
        self.assertEqual(menu.parse("name,price,category,available\n")[1], ["the file has no dishes"])
        long = "name,price,category,available\n" + "".join(f"Dish {n},4.00,Mains,yes\n" for n in range(501))
        self.assertEqual(menu.parse(long)[1], ["a menu can have 500 dishes, this file has 501"])
        self.assertEqual((await self.send(None)).status, 400)

    async def test_only_a_manager_of_the_restaurant(self):
        self.assertEqual((await self.send(GOOD, staff_of=2)).status, 404)
        self.assertEqual((await self.send(GOOD, staff_of=None)).status, 404)
        self.assertEqual(await self.show(), {"menu": {}})
