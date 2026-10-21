"""Number, money, percent and date-label formatting used across the app."""
from __future__ import annotations

import math
from datetime import date, timedelta

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_LONG = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WEEKDAYS_PLURAL = ["Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays", "Sundays"]
EPOCH = date(1970, 1, 1)


def _finite(v) -> bool:
    try:
        return v is not None and math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def money(v, sym: str = "$", full: bool = False) -> str:
    """Compact money: $1.55M, $12.3K, $1,234, $12.50. ``full`` gives $1,234,567."""
    if not _finite(v):
        return "—"
    v = float(v)
    a = abs(v)
    if full:
        s = f"{a:,.2f}" if (a < 100 and a % 1) else f"{a:,.0f}"
    elif a >= 1e9:
        s = f"{a / 1e9:.2f}B"
    elif a >= 1e6:
        s = f"{a / 1e6:.2f}M"
    elif a >= 1e4:
        s = f"{a / 1e3:.1f}K"
    elif a >= 1000:
        s = f"{round(a):,}"
    else:
        s = f"{a:.2f}" if (a < 100 and a % 1) else f"{a:.0f}"
    return ("−" if v < 0 else "") + sym + s


def num(v) -> str:
    if not _finite(v):
        return "—"
    v = float(v)
    a = abs(v)
    if a >= 1e6:
        return f"{v / 1e6:.2f}M"
    if a >= 1e4:
        return f"{v / 1e3:.1f}K"
    return f"{round(v):,}"


def pct(v, dp: int = 1, signed: bool = False) -> str:
    if not _finite(v):
        return "—"
    v = float(v)
    s = f"{abs(v) * 100:.{dp}f}%"
    if not signed:
        return ("−" if v < 0 else "") + s
    return ("+" if v > 0 else "−" if v < 0 else "±") + s


def month_label(i: int) -> str:
    """Absolute month index (year*12 + month0) -> 'Mar 2026'."""
    return f"{MONTHS[i % 12]} {i // 12}"


def month_short(i: int) -> str:
    return f"{MONTHS[i % 12]} '{str(i // 12)[2:]}"


def range_label(a: int, b: int) -> str:
    if a == b:
        return month_label(a)
    if a // 12 == b // 12:
        return f"{MONTHS[a % 12]}–{MONTHS[b % 12]} {b // 12}"
    return f"{month_label(a)} – {month_label(b)}"


def day_label(day: int) -> str:
    """Days since 1970-01-01 -> 'Nov 28, 2025'."""
    d = EPOCH + timedelta(days=int(day))
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"
