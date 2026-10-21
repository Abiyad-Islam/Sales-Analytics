"""Revenue Lens: automatic insights from raw sales data."""
from __future__ import annotations

import pandas as pd

from .analysis import analyze
from .columns import ROLES, detect_columns
from .insights import Insight, briefing_text, generate
from .loader import Normalized, normalize, read_delimited_text, read_sales_file

__all__ = [
    "ROLES", "Insight", "Normalized", "analyze", "apply_filters", "briefing_text", "detect_columns",
    "generate", "normalize", "read_delimited_text", "read_sales_file",
]
__version__ = "1.0.0"

PERIODS = {
    "All time": None,
    "Last 12 months": 11,
    "Last 6 months": 5,
    "Last 3 months": 2,
    "Year to date": "ytd",
}


def apply_filters(recs: pd.DataFrame, data_end: pd.Timestamp, period: str = "All time",
                  category: str | None = None, region: str | None = None, channel: str | None = None) -> pd.DataFrame:
    """Filter records by a period (whole calendar months back from the latest date) and dimensions."""
    back = PERIODS.get(period)
    out = recs
    if back is not None:
        if back == "ytd":
            start = pd.Timestamp(year=data_end.year, month=1, day=1)
        else:
            m = data_end.year * 12 + data_end.month - 1 - back
            start = pd.Timestamp(year=m // 12, month=m % 12 + 1, day=1)
        out = out[out["t"] >= start]
    if category:
        out = out[out["cat"] == category]
    if region:
        out = out[out["reg"] == region]
    if channel:
        out = out[out["ch"] == channel]
    return out
