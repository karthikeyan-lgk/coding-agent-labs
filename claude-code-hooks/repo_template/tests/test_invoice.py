import unittest

from ledgerline.invoice import subtotal, total


class InvoiceTest(unittest.TestCase):
    def test_subtotal(self):
        self.assertEqual(subtotal([(1000, 2), (250, 4)]), 3000)

    def test_total_with_tax(self):
        self.assertEqual(total([(1000, 2), (250, 4)]), 3540)

    def test_total_rounds_half_up(self):
        self.assertEqual(total([(25, 1)], tax_rate=0.1), 28)
