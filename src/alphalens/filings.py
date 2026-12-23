"""Turns a raw SEC filing into plain lines, keeping table cells apart with ' | '."""
import html
import re

_SKIP = re.compile(r"(?is)<(script|style)\b.*?</\1>")
_CELL = re.compile(r"(?is)<t([dh])\b[^>]*>(.*?)</t\1>")
_TAG = re.compile(r"<[^>]+>")
_BREAK = re.compile(r"(?i)</(?:p|div|tr|table|h\d|title)>|<(?:br|hr)\b[^>]*>")
_SPACE = re.compile(r"\s+")


def rows(raw: str) -> list[str]:
    """One string per paragraph or table row."""
    if re.search(r"(?i)<html|<table|<p\b", raw):
        raw = _SPACE.sub(" ", _SKIP.sub(" ", raw))
        raw = _CELL.sub(lambda m: _TAG.sub(" ", m.group(2)) + "\x1f", raw)
        raw = _BREAK.sub("\n", raw)
    raw = html.unescape(_TAG.sub("", raw))
    out = []
    for line in raw.split("\n"):
        cells = [_SPACE.sub(" ", c).strip() for c in line.split("\x1f")]
        cells = [c for c in cells if c]
        if cells:
            out.append(" | ".join(cells))
    return out
