"""Read sales files and turn raw rows into clean, typed records."""
from __future__ import annotations

import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .columns import norm
from .parsing import make_date_parser, to_datetimes, to_numbers

TEXT_FIELDS = {"customer": "c", "product": "p", "category": "cat", "region": "reg", "channel": "ch", "rep": "rep"}
_CURRENCY = re.compile(r"R\$|CHF|kr|[$€£¥₹₩₺₽]")


def _clean_headers(df: pd.DataFrame) -> pd.DataFrame:
    cols, seen = [], {}
    for c in df.columns:
        name = str(c).strip()
        if not name or name.lower().startswith("unnamed:"):
            name = f"Column {len(cols) + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name} ({seen[name]})"
        else:
            seen[name] = 1
        cols.append(name)
    df = df.copy()
    df.columns = cols
    return df.dropna(how="all")


def read_sales_file(data: bytes, filename: str) -> tuple[pd.DataFrame, str]:
    """Return (raw dataframe, description). Supports CSV/TSV/TXT, Excel (.xlsx/.xlsm) and JSON."""
    ext = Path(filename).suffix.lower()
    if ext in (".xlsx", ".xlsm", ".xls"):
        sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, dtype=object)
        name, df = max(sheets.items(), key=lambda kv: len(kv[1]))
        label = filename + (f" › {name}" if len(sheets) > 1 else "")
        return _clean_headers(df), label
    if ext == ".json":
        obj = json.loads(data.decode("utf-8-sig"))
        rows = obj if isinstance(obj, list) else obj.get("data") or obj.get("rows") or []
        return _clean_headers(pd.DataFrame(rows)), filename
    text = data.decode("utf-8-sig", errors="replace")
    return read_delimited_text(text), filename


def read_delimited_text(text: str) -> pd.DataFrame:
    """Parse pasted or uploaded delimited text, sniffing comma / semicolon / tab / pipe."""
    first = text.lstrip().split("\n", 1)[0]
    counts = {d: first.count(d) for d in [",", ";", "\t", "|"]}
    sep = max(counts, key=counts.get) if max(counts.values()) else ","
    df = pd.read_csv(io.StringIO(text), sep=sep, dtype=str, keep_default_na=False, skip_blank_lines=True,
                     engine="python")
    df = df.replace({"": np.nan})
    return _clean_headers(df)


@dataclass
class Normalized:
    records: pd.DataFrame | None = None
    notes: list = field(default_factory=list)
    has: dict = field(default_factory=dict)
    currency: str | None = None
    skipped: int = 0
    negatives: int = 0
    error: str | None = None
    data_end: pd.Timestamp | None = None


def _median(a) -> float:
    a = np.asarray(a, dtype=float)
    return float(np.median(a)) if a.size else float("nan")


def normalize(df: pd.DataFrame, mapping: dict) -> Normalized:
    """Turn raw rows into typed records with one row per order line."""
    notes: list[str] = []
    if not mapping.get("date"):
        return Normalized(error="No date column found. Pick the column that holds the order or invoice date.")
    if not mapping.get("revenue") and not mapping.get("unitPrice"):
        return Normalized(error="No revenue column found. Pick a sales amount column, or a unit price column "
                                "(revenue is then quantity × price).")
    n = len(df)
    sample_n = min(n, 3000)
    head = df.head(sample_n)

    dcol = df[mapping["date"]]
    dp = make_date_parser(head[mapping["date"]].tolist())
    if not dp.ambiguous:
        notes.append("Dates read as " + ("day/month/year." if dp.dmy else "month/day/year."))
    t = to_datetimes(dcol, dp)

    currency = None
    cur_col = mapping.get("revenue") or mapping.get("unitPrice")
    for v in head[cur_col].tolist():
        if isinstance(v, str):
            m = _CURRENCY.search(v)
            if m:
                currency = m.group(0)
                break

    q = to_numbers(df[mapping["quantity"]]) if mapping.get("quantity") else pd.Series(1.0, index=df.index)
    q = q.fillna(1.0)
    price = to_numbers(df[mapping["unitPrice"]]) if mapping.get("unitPrice") else pd.Series(np.nan, index=df.index)

    # discount: a 0–1 rate, a 0–100 percent, or an amount of money
    disc_mode = None
    disc = pd.Series(np.nan, index=df.index)
    if mapping.get("discount"):
        disc = to_numbers(df[mapping["discount"]])
        hd = disc.head(sample_n).dropna()
        mx = float(hd.max()) if len(hd) else 0.0
        small_int = bool(((hd <= 1) | (hd == hd.round())).all())
        nh = norm(mapping["discount"])
        if mx <= 1:
            disc_mode = "rate"
        elif mx <= 100 and (re.search(r"%|rate|pct|percent", nh) or (small_int and not re.search(r"amount|amt|value", nh))):
            disc_mode = "pct"
        else:
            disc_mode = "amount"
    if disc_mode == "rate":
        rate = disc
    elif disc_mode == "pct":
        rate = disc / 100
    elif disc_mode == "amount":
        gross = q * price
        rate = (disc / gross).where(gross != 0)
    else:
        rate = pd.Series(np.nan, index=df.index)

    if mapping.get("revenue"):
        rev = to_numbers(df[mapping["revenue"]])
    else:
        rev = q * price
        if disc_mode == "amount":
            rev = rev - disc.fillna(0)
        elif disc_mode:
            rev = rev * (1 - rate.fillna(0))

    # cost: per unit, or a line total?
    cost_unit = False
    if mapping.get("cost"):
        cost = to_numbers(df[mapping["cost"]])
        nh = norm(mapping["cost"])
        if re.search(r"unit|per|each", nh):
            cost_unit = True
        elif mapping.get("quantity"):
            hq, hc, hr = q.head(sample_n), cost.head(sample_n), rev.head(sample_n)
            ok = (hq >= 2) & (hc > 0) & (hr > 0)
            if ok.sum() >= 5:
                mr = _median(hc[ok] / hr[ok])
                mu = _median(hc[ok] * hq[ok] / hr[ok])
                cost_unit = mr < 0.5 and 0.05 < mu < 1.3
        notes.append("Cost treated as " + ("cost per unit (× quantity)." if cost_unit else "total cost per row."))

    if mapping.get("profit"):
        prof = to_numbers(df[mapping["profit"]])
    elif mapping.get("cost"):
        prof = rev - (cost * q if cost_unit else cost)
    else:
        prof = pd.Series(np.nan, index=df.index)

    valid = t.notna() & rev.notna() & np.isfinite(rev)
    skipped = int((~valid).sum())

    def text(key: str, fill: str | None):
        col = mapping.get(key)
        if not col:
            return pd.Series(fill, index=df.index, dtype=object)
        s = df[col].astype(object).map(lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) else str(v).strip())
        s = s.map(lambda v: v if v else None)
        return s.fillna(fill) if fill is not None else s

    recs = pd.DataFrame({
        "t": t,
        "o": text("orderId", None),
        "c": text("customer", None),
        "p": text("product", "(none)"),
        "cat": text("category", "(none)"),
        "reg": text("region", "(none)"),
        "ch": text("channel", "(none)"),
        "rep": text("rep", "(none)"),
        "q": q.astype(float),
        "rev": rev.astype(float),
        "prof": prof.astype(float),
        "rate": rate.clip(0, 1).astype(float),
    })
    recs["o"] = recs["o"].where(recs["o"].notna(), "#" + pd.Series(np.arange(n), index=df.index).astype(str))
    recs = recs[valid].reset_index(drop=True)
    recs["day"] = (recs["t"].values.astype("datetime64[D]").astype(np.int64))
    recs["hr"] = recs["t"].dt.hour

    negatives = int((recs["rev"] < 0).sum())
    timed = int(((recs["t"].dt.hour != 0) | (recs["t"].dt.minute != 0)).sum())
    if skipped:
        notes.append(f"{skipped:,} row{'' if skipped == 1 else 's'} skipped because the date or amount could not be read.")
    if negatives:
        notes.append(f"{negatives:,} row{' has' if negatives == 1 else 's have'} negative revenue (returns or credits); kept in totals.")
    if not mapping.get("orderId"):
        notes.append("No order ID column, so each row counts as one order.")
    if not mapping.get("customer"):
        notes.append("No customer column, so customer segments, cohorts and repeat rate are unavailable.")
    if not mapping.get("revenue"):
        notes.append("Revenue computed as quantity × unit price" + (" minus discount." if mapping.get("discount") else "."))

    has = {
        "customer": bool(mapping.get("customer")), "product": bool(mapping.get("product")),
        "category": bool(mapping.get("category")), "region": bool(mapping.get("region")),
        "channel": bool(mapping.get("channel")), "rep": bool(mapping.get("rep")),
        "profit": bool(mapping.get("profit") or mapping.get("cost")), "discount": bool(mapping.get("discount")),
        "quantity": bool(mapping.get("quantity")), "orderId": bool(mapping.get("orderId")),
        "time": len(recs) > 0 and timed / len(recs) > 0.3,
    }
    return Normalized(recs, notes, has, currency, skipped, negatives, None,
                      recs["t"].max() if len(recs) else None)
