"""Tolerant parsers for the messy numbers and dates found in real sales exports."""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from typing import Callable, Iterable

import numpy as np
import pandas as pd

NAN = float("nan")
_STRIP = re.compile(r"[^\d.,\-%]")
_LEADING_NUM = re.compile(r"-?(?:\d+\.?\d*|\.\d+)")
_EU_THOUSANDS = re.compile(r"-?\d{1,3}(\.\d{3})+(,\d+)?")
_EU_DECIMAL = re.compile(r"-?\d+,\d{1,2}")
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def parse_number(v) -> float:
    """'$1,234.50' -> 1234.5, '€1.234,50' -> 1234.5, '(10)' -> -10, '15%' -> 15. Unreadable -> NaN."""
    if v is None:
        return NAN
    if isinstance(v, (bool, np.bool_)):
        return float(v)
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v)
    s = str(v).strip()
    if not s:
        return NAN
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg, s = True, s[1:-1]
    s = _STRIP.sub("", s)
    if not re.search(r"\d", s):
        return NAN
    s = s.replace("%", "")
    if _EU_THOUSANDS.fullmatch(s):
        s = s.replace(".", "").replace(",", ".")
    elif _EU_DECIMAL.fullmatch(s):
        s = s.replace(",", ".")
    else:
        s = s.replace(",", "")
    m = _LEADING_NUM.match(s)
    if not m:
        return NAN
    n = float(m.group(0))
    return -n if neg else n


def _mk(y, mo, d, hh=None, mi=None):
    if not (1 <= mo <= 12 and 1 <= d <= 31 and 1900 < y < 2200):
        return None
    try:
        return datetime(y, mo, d, int(hh or 0), int(mi or 0))
    except ValueError:
        return None


def _month_from_name(s: str) -> int:
    s = s.lower()
    for i, m in enumerate(_MONTHS):
        if s.startswith(m):
            return i + 1
    return 0


_ISO = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[T ](\d{1,2}):(\d{2}))?")
_NUMERIC = re.compile(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})(?:[T ,]+(\d{1,2}):(\d{2})(?::\d{2})?\s*([ap]m)?)?", re.I)
_DMONY = re.compile(r"^(\d{1,2})[\s\-]([A-Za-z]{3,9})[\s\-,]+(\d{2,4})")
_MONDY = re.compile(r"^([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})")


def parse_date(v, dmy: bool = False):
    """Return a naive ``datetime`` or ``None``. ``dmy`` decides 03/04/2025 ambiguity."""
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, pd.Timestamp):
        return None if pd.isna(v) else v.to_pydatetime().replace(tzinfo=None)
    if isinstance(v, datetime):
        return v.replace(tzinfo=None)
    if isinstance(v, np.datetime64):
        return None if np.isnat(v) else pd.Timestamp(v).to_pydatetime()
    if isinstance(v, (int, float, np.integer, np.floating)):
        v = float(v)
        if 20000 < v < 80000:  # Excel serial date
            return datetime(1899, 12, 30) + timedelta(days=v)
        return None
    s = str(v).strip()
    if not s:
        return None
    m = _ISO.match(s)
    if m:
        return _mk(int(m[1]), int(m[2]), int(m[3]), m[4], m[5])
    m = _NUMERIC.match(s)
    if m:
        y = int(m[3])
        if y < 100:
            y += 2000 if y < 70 else 1900
        a, b = int(m[1]), int(m[2])
        mo, d = (b, a) if dmy else (a, b)
        hh = m[4]
        if hh and m[6]:
            hh = int(hh) % 12 + (12 if m[6].lower() == "pm" else 0)
        return _mk(y, mo, d, hh, m[5])
    m = _DMONY.match(s)
    if m:
        y = int(m[3])
        if y < 100:
            y += 2000
        return _mk(y, _month_from_name(m[2]), int(m[1]))
    m = _MONDY.match(s)
    if m:
        return _mk(int(m[3]), _month_from_name(m[1]), int(m[2]))
    if re.search(r"[a-z]{3}", s, re.I) and re.search(r"\d{4}", s):
        try:
            from dateutil import parser as du

            return du.parse(s).replace(tzinfo=None)
        except (ValueError, OverflowError, TypeError):
            return None
    return None


def make_date_parser(samples: Iterable) -> Callable:
    """Decide day-first vs month-first from samples where one part is > 12."""
    day_first = month_first = False
    for s in samples:
        m = re.match(r"^\s*(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})", str(s))
        if m:
            if int(m[1]) > 12:
                day_first = True
            if int(m[2]) > 12:
                month_first = True
    dmy = day_first and not month_first

    def f(v):
        return parse_date(v, dmy)

    f.dmy = dmy
    f.ambiguous = not day_first and not month_first
    return f


def to_numbers(col: pd.Series) -> pd.Series:
    """Vectorised parse_number (maps unique values once)."""
    if pd.api.types.is_numeric_dtype(col) and not pd.api.types.is_bool_dtype(col):
        return col.astype(float)
    uniq = pd.unique(col.astype(object))
    lookup = {u: parse_number(u) for u in uniq}
    return col.astype(object).map(lookup).astype(float)


def to_datetimes(col: pd.Series, parser: Callable) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(col):
        out = pd.to_datetime(col, errors="coerce")
        try:
            out = out.dt.tz_localize(None)
        except (TypeError, AttributeError):
            pass
        return out.astype("datetime64[ns]")
    obj = col.astype(object)
    uniq = pd.unique(obj)
    lookup = {}
    for u in uniq:
        try:
            lookup[u] = parser(u)
        except TypeError:  # unhashable / odd cell types
            lookup[u] = None
    return pd.to_datetime(obj.map(lookup), errors="coerce").astype("datetime64[ns]")
