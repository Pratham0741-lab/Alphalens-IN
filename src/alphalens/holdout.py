"""Keeps the hidden test period out of Steps 1-7.

Every event table needs these columns:
  event_id       unique id
  announced_at   when the result became public (IST)
  exit_date      last day of the holding period (NaT if not known yet)

split_and_store() is the only way events are written, and load_events() the only
way Steps 3-7 read them. load_holdout() refuses to run until the final model has
been locked in writing, and then works once.

This guards against mistakes. It can't stop someone opening the file by hand.
"""
import hashlib
import json
import os
from datetime import datetime, timezone

import pandas as pd
import yaml

from .config import Settings

REQUIRED = ("event_id", "announced_at", "exit_date")
LOCK_FIELDS = ("model", "settings", "pass_mark", "locked_on")
IST = "Asia/Kolkata"


class HoldoutError(RuntimeError):
    """An attempt to use hidden data, or to use it wrongly."""


def _ist_day(col: pd.Series) -> pd.Series:
    """Calendar day in India. Times without a zone are taken as IST."""
    t = pd.to_datetime(col)
    if t.dt.tz is not None:
        t = t.dt.tz_convert(IST).dt.tz_localize(None)
    return t.dt.normalize()


def classify(events: pd.DataFrame, s: Settings) -> pd.Series:
    """Label each event 'visible', 'hidden', 'purged' or 'after'.

    purged: announced before the hidden period, but its trade is still open when
    that period starts, or its exit date is unknown.
    """
    missing = [c for c in REQUIRED if c not in events]
    if missing:
        raise HoldoutError(f"event table is missing {missing}")
    if events["event_id"].duplicated().any():
        raise HoldoutError("duplicate event_id")
    day, out = _ist_day(events["announced_at"]), _ist_day(events["exit_date"])
    if day.isna().any():
        raise HoldoutError("events without an announcement date cannot be classified")
    start, end = pd.Timestamp(s.holdout.start), pd.Timestamp(s.holdout.end)
    label = pd.Series("visible", index=events.index)
    label[(day < start) & ~(out < start)] = "purged"  # NaT compares False, so it is purged
    label[(day >= start) & (day <= end)] = "hidden"
    label[day > end] = "after"
    return label


def split_and_store(events: pd.DataFrame, s: Settings) -> dict:
    """Write visible and hidden events to separate folders. Returns counts only."""
    if s.paths.holdout_receipt.exists():
        raise HoldoutError("the hidden period was already opened; events are frozen")
    label = classify(events, s)
    s.paths.events.mkdir(parents=True, exist_ok=True)
    s.paths.holdout.mkdir(parents=True, exist_ok=True)
    events[label == "visible"].to_parquet(s.paths.events / "events.parquet", index=False)
    events[label == "hidden"].to_parquet(s.paths.holdout / "events.parquet", index=False)
    counts = {k: int((label == k).sum()) for k in ("visible", "hidden", "purged", "after")}
    (s.paths.events / "split_counts.json").write_text(json.dumps(counts, indent=2))
    return counts


def load_events(s: Settings) -> pd.DataFrame:
    """Events for Steps 3-7. Fails if anything hidden or purged has slipped in."""
    df = pd.read_parquet(s.paths.events / "events.parquet")
    bad = classify(df, s) != "visible"
    if bad.any():
        raise HoldoutError(f"{int(bad.sum())} events touch the hidden period")
    return df


def assert_before_holdout(dates: pd.Series, s: Settings) -> None:
    """For prices and features: stop if any date falls on or after the hidden start."""
    if (_ist_day(dates) >= pd.Timestamp(s.holdout.start)).any():
        raise HoldoutError("data reaches into the hidden period")


def lock_mark(s: Settings) -> str:
    """Fingerprint of the lock file, the same whatever the line endings."""
    return hashlib.sha256(s.paths.final_lock.read_text(encoding="utf-8").encode()).hexdigest()


def load_holdout(s: Settings, approved_lock: str) -> pd.DataFrame:
    """Step 8 only, and works once. Needs the written lock file and its fingerprint, typed in by whoever runs the test."""
    lock = s.paths.final_lock
    if not lock.exists():
        raise HoldoutError(f"refused: final model is not locked ({lock.name} is missing)")
    text = lock.read_text(encoding="utf-8")
    content = yaml.safe_load(text)
    missing = [f for f in LOCK_FIELDS if not isinstance(content, dict) or not content.get(f)]
    if missing:
        raise HoldoutError(f"refused: lock file is missing {missing}")
    if approved_lock != lock_mark(s):
        raise HoldoutError("refused: this is not the approved lock file")
    df = pd.read_parquet(s.paths.holdout / "events.parquet")
    receipt = s.paths.holdout_receipt
    receipt.parent.mkdir(parents=True, exist_ok=True)
    try:  # "x" fails if the file exists, so two runs can't both get through
        with open(receipt, "x", encoding="utf-8") as f:
            json.dump({"opened_at": datetime.now(timezone.utc).isoformat(),
                       "lock_sha256": approved_lock,
                       "events": len(df)}, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
    except FileExistsError:
        raise HoldoutError("refused: the hidden period was already opened once") from None
    return df
