"""Polite, cached access to SEC EDGAR.

SEC allows automated access up to 10 requests a second with a contact email in the
User-Agent. This stays at 8. The email is read from config/local.yaml (git-ignored)
and is only ever sent to sec.gov.
"""
import json
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import yaml

from .config import ROOT

# CIK -> index symbols that the filer stood for, with the dates each applied.
COMPANIES = {
    1067491: [("INFY", None, None)],
    1123799: [("WIPRO", None, None)],
    1144967: [("HDFCBANK", None, None)],
    1103838: [("ICICIBANK", None, None)],
    1135951: [("DRREDDY", None, None)],
    926042: [("TATAMOTORS", None, None)],
    # Sterlite Industries until it merged into Sesa Goa, later renamed Vedanta.
    1370431: [("STER", None, "2013-08-31"), ("VEDL", "2013-09-01", None)],
}
RATE = 8.0


class Client:
    def __init__(self, cache: Path, root: Path = ROOT, opener=None):
        cfg = yaml.safe_load((root / "config" / "local.yaml").read_text(encoding="utf-8"))
        self.headers = {"User-Agent": f"AlphaLens research {cfg['sec_contact_email']}"}
        self.cache, self.open = cache, opener or urllib.request.urlopen
        self._lock, self._next = threading.Lock(), 0.0

    def _wait(self):
        with self._lock:
            now = time.monotonic()
            at = max(now, self._next)
            self._next = at + 1 / RATE
        time.sleep(max(0.0, at - now))

    def get(self, url: str, name: str, first_bytes: int | None = None) -> bytes:
        """Fetch once, then read from the cache. first_bytes asks for the start only."""
        if not (urlparse(url).hostname or "").endswith("sec.gov"):
            raise ValueError("this client only talks to sec.gov")
        path = self.cache / name
        if path.exists():
            return path.read_bytes()
        headers = dict(self.headers)
        if first_bytes:
            headers["Range"] = f"bytes=0-{first_bytes - 1}"
        for attempt in range(4):
            self._wait()
            try:
                with self.open(urllib.request.Request(url, headers=headers), timeout=60) as r:
                    body = r.read(first_bytes) if first_bytes else r.read()
                break
            except urllib.error.HTTPError as e:
                if e.code in (403, 404) or attempt == 3:
                    raise  # 403 means blocked: stop, do not push
                time.sleep(2 ** attempt)
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{threading.get_ident()}.tmp")
        tmp.write_bytes(body)
        tmp.replace(path)
        return body

    def map(self, fn, items, workers=8):
        with ThreadPoolExecutor(workers) as ex:
            return list(ex.map(fn, items))


def symbol_on(cik: int, day: pd.Timestamp) -> str | None:
    for sym, a, b in COMPANIES[cik]:
        if (a is None or day >= pd.Timestamp(a)) and (b is None or day <= pd.Timestamp(b)):
            return sym
    return None


def filing_index(client: Client) -> pd.DataFrame:
    """Every 6-K of the chosen companies. accepted_utc is SEC's acceptance time."""
    cols = ["form", "filingDate", "acceptanceDateTime", "accessionNumber", "primaryDocument", "size"]

    def one(cik):
        base = "https://data.sec.gov/submissions/"
        top = json.loads(client.get(f"{base}CIK{cik:010d}.json", f"index/{cik}.json"))
        parts = [top["filings"]["recent"]]
        for f in top["filings"]["files"]:
            parts.append(json.loads(client.get(base + f["name"], f"index/{f['name']}")))
        df = pd.concat([pd.DataFrame({c: p[c] for c in cols}) for p in parts], ignore_index=True)
        df["cik"] = cik
        return df

    df = pd.concat(client.map(one, list(COMPANIES)), ignore_index=True)
    df = df[df["form"].isin(["6-K", "6-K/A"])].drop_duplicates("accessionNumber")
    df["accepted_utc"] = pd.to_datetime(df["acceptanceDateTime"], utc=True)
    return df.sort_values(["cik", "accepted_utc"]).reset_index(drop=True)


def text_url(cik: int, accession: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}.txt"
