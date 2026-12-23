"""What a trade costs. All rates come from config/costs.yaml."""
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

import pandas as pd
import yaml

from .config import ROOT


class Costs:
    def __init__(self, cfg: dict, slippage_times: float = 1.0):
        self.cfg, self.times = cfg, float(slippage_times)
        self._sec = self._table(cfg["sec_fee_per_million"])
        self._finra = self._table(cfg["finra_fee_per_share"])

    @classmethod
    def load(cls, slippage_times: float = 1.0, root: Path = ROOT) -> "Costs":
        return cls(yaml.safe_load((root / "config" / "costs.yaml").read_text(encoding="utf-8")), slippage_times)

    @staticmethod
    def _table(t: dict):
        rows = sorted((pd.Timestamp(k), v) for k, v in t.items())
        return [r[0] for r in rows], [r[1] for r in rows]

    @staticmethod
    def _on(table, day):
        i = bisect_right(table[0], pd.Timestamp(day)) - 1
        if i < 0:
            raise ValueError(f"no fee rate for {pd.Timestamp(day).date()}")
        return table[1][i]

    def slippage(self, price: float) -> float:
        """Dollars a share lost against the opening price, on one side."""
        s = self.cfg["slippage"]
        return self.times * max(s["cents"], s["of_price"] * price)

    def commission(self, shares: float, price: float) -> float:
        c = self.cfg["commission"]
        return min(max(c["per_share"] * shares, c["minimum"]), c["most_of_value"] * shares * price)

    @lru_cache(maxsize=None)
    def rates(self, day):
        """(SEC fee as a share of value, FINRA fee a share, most per trade) on that day."""
        return (self._on(self._sec, day) / 1e6, *self._on(self._finra, day))

    def sale_fees(self, shares: float, price: float, day) -> float:
        sec, per_share, most = self.rates(day)
        return sec * shares * price + min(per_share * shares, most)

    def holding(self, shares: float, days: int) -> float:
        """The depositary's fee for the calendar days held."""
        return self.cfg["depositary_fee_per_year"] * shares * days / 365
