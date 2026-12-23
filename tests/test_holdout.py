import pandas as pd
import pytest

from alphalens.config import load_settings
from alphalens.holdout import (HoldoutError, assert_before_holdout, classify, load_events,
                               load_holdout, lock_mark, split_and_store)

LOCK = "model: m\nsettings: {a: 1}\npass_mark: beats baseline\nlocked_on: 2027-01-01\n"


@pytest.fixture
def s(tmp_path):
    s = load_settings()
    for name in type(s.paths).model_fields:
        setattr(s.paths, name, tmp_path / name)
    return s


def events(*rows):
    df = pd.DataFrame(rows, columns=["event_id", "announced_at", "exit_date"])
    df["announced_at"] = pd.to_datetime(df["announced_at"])
    df["exit_date"] = pd.to_datetime(df["exit_date"])
    return df


SAMPLE = [
    ("old", "2025-07-10 18:00", "2025-08-08"),
    ("exit_day_before", "2025-10-15 18:00", "2025-11-14"),
    ("exit_on_start", "2025-10-16 18:00", "2025-11-15"),
    ("exit_inside", "2025-11-14 23:59", "2025-12-15"),
    ("exit_unknown", "2025-10-01 18:00", None),
    ("first_hidden", "2025-11-15 00:00", "2025-12-16"),
    ("last_hidden", "2026-11-14 23:59", "2026-12-14"),
    ("after", "2026-11-15 00:00", "2026-12-15"),
]


def test_dates_match_what_was_agreed():
    h = load_settings().holdout
    assert (str(h.start), str(h.end)) == ("2025-11-15", "2026-11-14")


def test_labels_at_every_boundary(s):
    got = dict(zip([r[0] for r in SAMPLE], classify(events(*SAMPLE), s)))
    assert got == {"old": "visible", "exit_day_before": "visible", "exit_on_start": "purged",
                   "exit_inside": "purged", "exit_unknown": "purged", "first_hidden": "hidden",
                   "last_hidden": "hidden", "after": "after"}


def test_utc_times_are_read_as_india_time(s):
    df = events(("x", "2025-11-14 19:00", "2025-12-15"))  # 00:30 IST on 15 Nov
    df["announced_at"] = df["announced_at"].dt.tz_localize("UTC")
    assert classify(df, s).tolist() == ["hidden"]


def test_split_stores_them_apart(s):
    counts = split_and_store(events(*SAMPLE), s)
    assert counts == {"visible": 2, "hidden": 2, "purged": 3, "after": 1}
    assert set(load_events(s)["event_id"]) == {"old", "exit_day_before"}


def test_refuses_without_lock(s):
    split_and_store(events(*SAMPLE), s)
    with pytest.raises(HoldoutError, match="not locked"):
        load_holdout(s, "")
    assert not s.paths.holdout_receipt.exists()


@pytest.mark.parametrize("text", ["", "model: m\n", LOCK.replace("beats baseline", "")])
def test_refuses_incomplete_lock(s, text):
    split_and_store(events(*SAMPLE), s)
    s.paths.final_lock.write_text(text)
    with pytest.raises(HoldoutError, match="missing"):
        load_holdout(s, lock_mark(s))


def test_opens_once_only(s):
    split_and_store(events(*SAMPLE), s)
    s.paths.final_lock.write_text(LOCK)
    assert set(load_holdout(s, lock_mark(s))["event_id"]) == {"first_hidden", "last_hidden"}
    with pytest.raises(HoldoutError, match="already opened"):
        load_holdout(s, lock_mark(s))
    with pytest.raises(HoldoutError, match="already opened"):
        split_and_store(events(*SAMPLE), s)


def test_refuses_another_lock_than_the_approved_one(s):
    split_and_store(events(*SAMPLE), s)
    s.paths.final_lock.write_text(LOCK)
    approved = lock_mark(s)
    s.paths.final_lock.write_text(LOCK.replace("a: 1", "a: 2"))
    for mark in (approved, "", None):
        with pytest.raises(HoldoutError, match="not the approved"):
            load_holdout(s, mark)
    assert not s.paths.holdout_receipt.exists()


def test_planted_hidden_event_is_caught(s):
    split_and_store(events(*SAMPLE), s)
    events(*SAMPLE).to_parquet(s.paths.events / "events.parquet")
    with pytest.raises(HoldoutError, match="touch the hidden"):
        load_events(s)


def test_price_guard(s):
    assert_before_holdout(pd.Series(["2025-11-14"]), s)
    with pytest.raises(HoldoutError):
        assert_before_holdout(pd.Series(["2025-11-14", "2025-11-15"]), s)


def test_bad_tables_are_rejected(s):
    with pytest.raises(HoldoutError, match="missing"):
        classify(pd.DataFrame({"event_id": [1]}), s)
    with pytest.raises(HoldoutError, match="without an announcement"):
        classify(events(("x", None, "2025-01-01")), s)
    with pytest.raises(HoldoutError, match="duplicate"):
        classify(events(SAMPLE[0], SAMPLE[0]), s)


def test_real_project_cannot_be_opened_by_accident():
    """No fingerprint, no data. This never passes a right one, so running the tests cannot open the hidden period."""
    s = load_settings()
    opened = s.paths.holdout_receipt.exists()
    with pytest.raises(HoldoutError, match="refused"):
        load_holdout(s, "not a fingerprint")
    assert s.paths.holdout_receipt.exists() == opened
