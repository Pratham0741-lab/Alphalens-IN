"""Was a company in the Nifty 50 on a given day?

config/index_members.yaml holds exact joining and leaving dates for our companies. The
free file of 216 full member lists is the independent check on it (tests/test_index.py).
"""
from functools import lru_cache

import pandas as pd
import yaml

from .config import ROOT

LISTS = ROOT / "data/raw/nifty50_weights/weights.csv"


@lru_cache(maxsize=1)
def _spans():
    return yaml.safe_load((ROOT / "config/index_members.yaml").read_text(encoding="utf-8"))


def member_lists() -> pd.DataFrame:
    """One row per dated list, True where the company was a member."""
    return pd.read_csv(LISTS, parse_dates=["DATE"], index_col="DATE").sort_index() > 0


def members_on(symbol: str, day, spans: dict | None = None) -> str:
    """'yes', 'no' or 'no data'."""
    s = spans or _spans()
    day = pd.Timestamp(day).normalize()
    if symbol not in s["members"] or day > pd.Timestamp(s["known_to"]):
        return "no data"
    for a, b in s["members"][symbol]:
        if day >= pd.Timestamp(a) and (b is None or day < pd.Timestamp(b)):
            return "yes"
    return "no"
