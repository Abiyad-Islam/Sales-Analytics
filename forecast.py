"""Small, explainable monthly revenue forecast.

Linear trend over the last 24 complete months. With two or more years of history it
first removes a multiplicative month-of-year seasonal index, then puts it back.
The band is an approximate 80% interval from the residual spread.
"""
from __future__ import annotations

import math


def linreg(xs, ys):
    n = len(xs)
    sx = sum(xs)
    sy = sum(ys)
    sxx = sum(x * x for x in xs)
    sxy = sum(x * y for x, y in zip(xs, ys))
    d = n * sxx - sx * sx
    b = (n * sxy - sx * sy) / d if d else 0.0
    return (sy - b * sx) / n, b


def forecast(vals, start_idx: int, horizon: int = 3):
    """``vals`` are complete monthly totals; ``start_idx`` is the absolute month index of vals[0]."""
    n = len(vals)
    if n < 6:
        return None
    use = min(n, 24)
    off = n - use
    ys = vals[off:]
    xs = list(range(off, n))
    seas = None
    if n >= 24:
        a, b = linreg(list(range(n)), vals)
        by = [[] for _ in range(12)]
        for i, v in enumerate(vals):
            f = a + b * i
            if f > 0:
                by[(start_idx + i) % 12].append(v / f)
        seas = [sum(x) / len(x) if x else 1.0 for x in by]
        mean = sum(seas) / 12
        seas = [x / mean for x in seas]

    def S(i):
        return seas[(start_idx + i) % 12] if seas else 1.0

    des = [ys[k] / S(xs[k]) for k in range(use)]
    a, b = linreg(xs, des)

    def fit(i):
        return (a + b * i) * S(i)

    ss = sum((ys[k] - fit(xs[k])) ** 2 for k in range(use))
    sd = math.sqrt(ss / max(1, use - 2))
    points = []
    for h in range(1, horizon + 1):
        i = n - 1 + h
        v = max(0.0, fit(i))
        w = 1.28 * sd * math.sqrt(1 + h / use)
        points.append({"idx": start_idx + i, "v": v, "lo": max(0.0, v - w), "hi": v + w})
    return {"points": points, "seasonal": seas is not None, "slope": b, "fitted": [fit(i) for i in range(n)]}
