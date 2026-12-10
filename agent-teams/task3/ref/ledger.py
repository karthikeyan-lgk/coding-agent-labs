from datetime import date
from decimal import Decimal
class UnbalancedError(ValueError):
    pass
class Ledger:
    def __init__(self):
        self.tx = {}; self.reversed = set(); self.is_rev = set()
    def post(self, day, memo, entries):
        if len(entries) < 2: raise ValueError("two entries")
        for a, amt in entries:
            if not a or any(seg == "" for seg in a.split(":")): raise ValueError("account")
            if Decimal(amt) == 0: raise ValueError("zero")
        if sum(Decimal(x) for _, x in entries) != 0: raise UnbalancedError("unbalanced")
        i = len(self.tx) + 1; self.tx[i] = (day, memo, [(a, Decimal(x)) for a, x in entries]); return i
    @staticmethod
    def _under(acc, root): return acc == root or acc.startswith(root + ":")
    def balance(self, account, as_of=None):
        return sum((x for d, _, es in self.tx.values() if as_of is None or d <= as_of for a, x in es if self._under(a, account)), Decimal(0))
    def reverse(self, txn_id, day):
        if txn_id not in self.tx: raise KeyError(txn_id)
        if txn_id in self.reversed or txn_id in self.is_rev: raise ValueError("already")
        _, _, es = self.tx[txn_id]
        i = self.post(day, f"Reversal of #{txn_id}", [(a, -x) for a, x in es]); self.reversed.add(txn_id); self.is_rev.add(i); return i
    def trial_balance(self, as_of=None):
        accs = sorted({a for _, _, es in self.tx.values() for a, _ in es}); out = {}
        for a in accs:
            b = sum((x for d, _, es in self.tx.values() if as_of is None or d <= as_of for aa, x in es if aa == a), Decimal(0))
            if b != 0: out[a] = b
        return out
    def history(self, account):
        rows = [(i, d, m, a, x) for i, (d, m, es) in self.tx.items() for a, x in es if self._under(a, account)]
        rows.sort(key=lambda r: (r[1], r[0], r[3])); return [(i, d, m, x) for i, d, m, a, x in rows]
