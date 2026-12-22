import unittest
from datetime import date
from pathlib import Path

from tidepool.tables import highest_tide, load, tides_on

DATA = Path(__file__).parent / "harbour.csv"


class TablesTest(unittest.TestCase):
    def test_load(self):
        self.assertEqual(len(load(DATA)), 8)

    def test_highest(self):
        self.assertEqual(highest_tide(load(DATA)).height_m, 4.6)

    def test_tides_on(self):
        self.assertEqual(len(tides_on(load(DATA), date(2026, 3, 2))), 4)


if __name__ == "__main__":
    unittest.main()
