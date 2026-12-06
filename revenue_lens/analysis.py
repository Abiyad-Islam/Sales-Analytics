"""Core sales analytics: KPIs, trends, breakdowns, Pareto, RFM, cohorts, timing and anomalies."""
from __future__ import annotations

import calendar
import math
import re

import numpy as np
import pandas as pd

from .forecast import forecast
from .formatting import MONTHS, MONTHS_LONG, WEEKDAYS, WEEKDAYS_PLURAL

DIMENSIONS = [("product", "p"), ("category", "cat"), ("region", "reg"), ("channel", "ch"), ("rep", "rep")]

SEGMENTS = [
    (r"^[1-2][1-2]$", "Hibernating", "muted", "Low priority. Include in seasonal broadcasts only; don’t spend on paid win-back."),
    (r"^[1-2][3-4]$", "At risk", "warn", "Send a personal win-back offer now; ask what changed."),
    (r"^[1-2]5$", "Can’t lose them", "bad", "Call or email personally. These were top buyers who stopped."),
    (r"^3[1-2]$", "About to sleep", "warn", "Recommend popular products and a limited-time reason to return."),
    (r"^33$", "Need attention", "info", "Re-engage with relevant bundles before they drift."),
    (r"^[3-4][4-5]$", "Loyal", "good", "Upsell higher-value products; invite reviews and referrals."),
    (r"^41$", "Promising", "info", "Build habit: onboarding series and a second-order incentive."),
    (r"^51$", "New customers", "info", "Welcome sequence; make the second purchase easy."),
    (r"^[4-5][2-3]$", "Potential loyalists", "good", "Offer membership or a loyalty program to lock in frequency."),
    (r"^5[4-5]$", "Champions", "good", "Reward them: early access, VIP perks. Don’t discount needlessly."),
]


def segment_for(r: int, f: int):
    code = f"{r}{f}"
    for pat, name, tone, action in SEGMENTS:
        if re.match(pat, code):
            return name, tone, action
    return SEGMENTS[0][1], SEGMENTS[0][2], SEGMENTS[0][3]


def month_index(ts) -> int:
    return ts.year * 12 + ts.month - 1


def days_in_month(i: int) -> int:
    return calendar.monthrange(i // 12, i % 12 + 1)[1]


def _wsum(arr, a: int, b: int) -> float:
    a = max(0, a)
    return float(np.sum(arr[a:b + 1])) if b >= a else 0.0


def quintile(values, higher_better: bool) -> list[int]:
    """Score 1–5 by quintile; tied values share the score of their average rank."""
    n = len(values)
    idx = sorted(range(n), key=lambda i: values[i])
    out = [0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and values[idx[j + 1]] == values[idx[i]]:
            j += 1
        p = ((i + j) / 2 + 0.5) / n
        s = min(5, max(1, math.ceil(p * 5)))
        if not higher_better:
            s = 6 - s
        for k in range(i, j + 1):
            out[idx[k]] = s
        i = j + 1
    return out


def pareto(values):
    vals = sorted((max(0.0, float(v)) for v in values), reverse=True)
    tot = sum(vals)
    if not tot or len(vals) < 3:
        return None
    cum, n80, curve = 0.0, 0, [(0.0, 0.0)]
    for i, v in enumerate(vals):
        cum += v
        curve.append(((i + 1) / len(vals), cum / tot))
        if not n80 and cum / tot >= 0.8:
            n80 = i + 1
    top20 = max(1, round(len(vals) * 0.2))
    return {
        "n": len(vals), "n80": n80, "pct80": n80 / len(vals),
        "top20share": sum(vals[:top20]) / tot, "top1share": vals[0] / tot, "curve": curve,
    }


def analyze(recs: pd.DataFrame, has: dict, data_end=None) -> dict:
    A: dict = {"n": int(len(recs)), "has": has}
    if not len(recs):
        return A
    recs = recs.copy()
    min_t, max_t = recs["t"].min(), recs["t"].max()
    data_end = data_end if data_end is not None else max_t
    mi_abs = (recs["t"].dt.year * 12 + recs["t"].dt.month - 1).astype(int)
    m0, m1 = int(mi_abs.min()), int(mi_abs.max())
    nM = m1 - m0 + 1
    recs["mi"] = mi_abs - m0
    partial = month_index(data_end) == m1 and data_end.day < days_in_month(m1) - 1
    last_c = nM - 2 if partial else nM - 1
    A.update(min_t=min_t, max_t=max_t, m0=m0, m1=m1, nM=nM, months=list(range(m0, m1 + 1)),
             partial=bool(partial), last_c=last_c)

    rev_total = float(recs["rev"].sum())
    prof_mask = recs["prof"].notna()

    # ---------- orders ----------
    orders = recs.groupby("o", sort=False).agg(t=("t", "min"), c=("c", "first"), rev=("rev", "sum")).reset_index()
    orders["mi"] = (orders["t"].dt.year * 12 + orders["t"].dt.month - 1 - m0).astype(int)
    m_rev = np.bincount(recs["mi"], weights=recs["rev"], minlength=nM)
    m_units = np.bincount(recs["mi"], weights=recs["q"], minlength=nM)
    m_prof = np.bincount(recs.loc[prof_mask, "mi"], weights=recs.loc[prof_mask, "prof"], minlength=nM)
    m_orders = np.bincount(orders["mi"], minlength=nM).astype(float)

    # ---------- customers ----------
    cust = pd.DataFrame()
    m_cust = np.zeros(nM)
    m_new_cust = np.zeros(nM)
    m_new_rev = np.zeros(nM)
    m_ret_rev = np.zeros(nM)
    co = orders[orders["c"].notna()]
    if has.get("customer") and len(co):
        cust = co.groupby("c").agg(first=("t", "min"), last=("t", "max"), n=("o", "count"), rev=("rev", "sum"))
        cust["fm"] = (cust["first"].dt.year * 12 + cust["first"].dt.month - 1 - m0).astype(int)
        m_cust = co.groupby("mi")["c"].nunique().reindex(range(nM), fill_value=0).to_numpy(dtype=float)
        m_new_cust = np.bincount(cust["fm"], minlength=nM).astype(float)
        is_new = co["mi"].to_numpy() == cust.loc[co["c"], "fm"].to_numpy()
        m_new_rev = np.bincount(co["mi"][is_new], weights=co["rev"][is_new], minlength=nM)
        m_ret_rev = np.bincount(co["mi"][~is_new], weights=co["rev"][~is_new], minlength=nM)
    n_cust = int(len(cust))
    repeat = int((cust["n"] >= 2).sum()) if n_cust else 0

    series = {
        "revenue": m_rev, "orders": m_orders, "units": m_units,
        "aov": np.divide(m_rev, m_orders, out=np.zeros(nM), where=m_orders > 0),
        "profit": m_prof if has.get("profit") else None,
        "margin": np.divide(m_prof, m_rev, out=np.zeros(nM), where=m_rev != 0) if has.get("profit") else None,
        "customers": m_cust if has.get("customer") else None,
        "new_customers": m_new_cust if has.get("customer") else None,
        "new_rev": m_new_rev if has.get("customer") else None,
        "ret_rev": m_ret_rev if has.get("customer") else None,
    }
    A["series"] = series
    prof_total = float(recs.loc[prof_mask, "prof"].sum())
    prof_rev = float(recs.loc[prof_mask, "rev"].sum())
    n_orders = int(len(orders))
    A["totals"] = {
        "revenue": rev_total, "orders": n_orders, "units": float(recs["q"].sum()),
        "aov": rev_total / n_orders if n_orders else 0.0,
        "profit": prof_total if has.get("profit") else float("nan"),
        "margin": prof_total / prof_rev if has.get("profit") and prof_rev else float("nan"),
        "customers": n_cust,
        "repeat_rate": repeat / n_cust if n_cust else float("nan"),
        "rev_per_customer": rev_total / n_cust if n_cust else float("nan"),
    }

    # ---------- comparison windows ----------
    W = 3 if last_c >= 5 else (1 if last_c >= 1 else 0)
    win = None
    if W:
        win = {"w": W, "cur": (last_c - W + 1, last_c), "prev": (last_c - 2 * W + 1, last_c - W),
               "yoy": (last_c - W + 1 - 12, last_c - 12) if last_c - W + 1 - 12 >= 0 else None}
    A["win"] = win
    delta: dict = {}
    if win:
        def ratio(num, den, w):
            d = _wsum(den, *w)
            return _wsum(num, *w) / d if d else float("nan")

        pairs = {
            "revenue": (_wsum(m_rev, *win["cur"]), _wsum(m_rev, *win["prev"])),
            "orders": (_wsum(m_orders, *win["cur"]), _wsum(m_orders, *win["prev"])),
            "aov": (ratio(m_rev, m_orders, win["cur"]), ratio(m_rev, m_orders, win["prev"])),
            "units": (_wsum(m_units, *win["cur"]), _wsum(m_units, *win["prev"])),
        }
        if has.get("profit"):
            pairs["profit"] = (_wsum(m_prof, *win["cur"]), _wsum(m_prof, *win["prev"]))
            pairs["margin"] = (ratio(m_prof, m_rev, win["cur"]), ratio(m_prof, m_rev, win["prev"]))
        if has.get("customer"):
            def active(w):
                a, b = max(0, w[0]), w[1]
                return co.loc[(co["mi"] >= a) & (co["mi"] <= b), "c"].nunique()

            pairs["customers"] = (active(win["cur"]), active(win["prev"]))
            pairs["new_customers"] = (_wsum(m_new_cust, *win["cur"]), _wsum(m_new_cust, *win["prev"]))
        for k, (c, p) in pairs.items():
            delta[k] = {"cur": c, "prev": p, "pct": (c - p) / abs(p) if p else float("nan"), "diff": c - p}
        if win["yoy"]:
            c, p = _wsum(m_rev, *win["cur"]), _wsum(m_rev, *win["yoy"])
            delta["revenue_yoy"] = {"cur": c, "prev": p, "pct": (c - p) / p if p else float("nan")}
    A["delta"] = delta

    A["forecast"] = forecast(list(m_rev[:last_c + 1]), m0, 3)

    # ---------- breakdowns ----------
    dims = {}
    for dk, f in DIMENSIONS:
        if not has.get(dk):
            continue
        g = recs.groupby(f, sort=False)
        tbl = pd.DataFrame({
            "rev": g["rev"].sum(),
            "prof": recs.assign(_p=recs["prof"].fillna(0)).groupby(f, sort=False)["_p"].sum(),
            "prof_rev": recs.assign(_r=recs["rev"].where(prof_mask, 0)).groupby(f, sort=False)["_r"].sum(),
            "q": g["q"].sum(),
            "orders": g["o"].nunique(),
            "customers": g["c"].nunique(),
        })
        monthly = recs.pivot_table(index=f, columns="mi", values="rev", aggfunc="sum", fill_value=0)
        monthly = monthly.reindex(columns=range(nM), fill_value=0).reindex(tbl.index, fill_value=0)
        rows = []
        for name, r in tbl.iterrows():
            m = monthly.loc[name].to_numpy(dtype=float)
            cur = _wsum(m, *win["cur"]) if win else float("nan")
            prev = _wsum(m, *win["prev"]) if win else float("nan")
            if prev > 0:
                growth = (cur - prev) / prev
            elif cur > 0:
                growth = float("inf")
            else:
                growth = float("nan")
            rows.append({
                "name": name, "rev": float(r["rev"]), "share": float(r["rev"]) / rev_total if rev_total else 0.0,
                "q": float(r["q"]), "orders": int(r["orders"]), "customers": int(r["customers"]),
                "prof": float(r["prof"]) if has.get("profit") else float("nan"),
                "margin": float(r["prof"]) / float(r["prof_rev"]) if has.get("profit") and r["prof_rev"] else float("nan"),
                "cur": cur, "prev": prev, "growth": growth, "diff": cur - prev, "spark": m.tolist(),
            })
        rows.sort(key=lambda x: -x["rev"])
        dims[dk] = rows
    A["dims"] = dims

    A["pareto"] = {}
    p_dim = "product" if "product" in dims else ("category" if "category" in dims else None)
    if p_dim:
        A["pareto"]["items"] = pareto([d["rev"] for d in dims[p_dim]])
        A["pareto"]["items_dim"] = p_dim
    if n_cust:
        A["pareto"]["customers"] = pareto(cust["rev"].tolist())

    # ---------- RFM ----------
    A["rfm"] = None
    A["top_customers"] = []
    if has.get("customer") and n_cust:
        end_day = int(np.datetime64(data_end, "D").astype(np.int64))
        last_day = cust["last"].values.astype("datetime64[D]").astype(np.int64)
        cust["recency"] = end_day + 1 - last_day
        cust["seg"] = ""
        if n_cust >= 20:
            rs = quintile(cust["recency"].tolist(), False)
            fs = quintile(cust["n"].tolist(), True)
            cust["r"], cust["f"] = rs, fs
            cust["seg"] = [segment_for(r, f)[0] for r, f in zip(rs, fs)]
            grid = [[{"n": 0, "rev": 0.0} for _ in range(5)] for _ in range(5)]
            for r, f, rv in zip(rs, fs, cust["rev"]):
                cell = grid[f - 1][r - 1]
                cell["n"] += 1
                cell["rev"] += float(rv)
            segs = []
            for name, sg in cust.groupby("seg"):
                _, tone, action = next((s[1], s[2], s[3]) for s in SEGMENTS if s[1] == name)
                cnt = len(sg)
                segs.append({
                    "name": name, "tone": tone, "action": action, "count": cnt, "rev": float(sg["rev"].sum()),
                    "cust_share": cnt / n_cust, "rev_share": float(sg["rev"].sum()) / rev_total if rev_total else 0.0,
                    "avg_recency": float(sg["recency"].mean()), "avg_orders": float(sg["n"].mean()),
                    "avg_spend": float(sg["rev"].mean()),
                })
            segs.sort(key=lambda s: -s["rev"])
            A["rfm"] = {"segments": segs, "grid": grid}
        top = cust.sort_values("rev", ascending=False).head(25)
        A["top_customers"] = [{
            "id": cid, "rev": float(r["rev"]), "n": int(r["n"]), "first": r["first"], "last": r["last"],
            "seg": r["seg"], "recency": int(r["recency"]), "share": float(r["rev"]) / rev_total if rev_total else 0.0,
        } for cid, r in top.iterrows()]

    # ---------- cohorts ----------
    A["cohorts"] = []
    if has.get("customer") and n_cust and nM >= 3:
        cm = co.groupby("c")["mi"].apply(set)
        by_cohort: dict = {}
        for cid, fm in cust["fm"].items():
            by_cohort.setdefault(int(fm), []).append(cid)
        out = []
        for k in sorted(by_cohort)[-12:]:
            ids = by_cohort[k]
            ret = []
            for j in range(1, 7):
                if k + j > last_c:
                    ret.append(None)
                else:
                    ret.append(sum(1 for c in ids if (k + j) in cm[c]) / len(ids))
            if len(ids) >= 3:
                out.append({"mi": m0 + k, "size": len(ids), "ret": ret})
        A["cohorts"] = out

    # ---------- timing ----------
    d0, d1 = int(recs["day"].min()), int(recs["day"].max())
    nD = d1 - d0 + 1
    daily = np.bincount(recs["day"] - d0, weights=recs["rev"], minlength=nD)
    wd_of = lambda d: (d + 3) % 7  # 1970-01-01 was a Thursday; Monday = 0
    wd_rev = np.bincount(wd_of(recs["day"].to_numpy()), weights=recs["rev"], minlength=7)
    wd_days = np.bincount(wd_of(np.arange(d0, d1 + 1)), minlength=7)
    A["weekday"] = [{"name": WEEKDAYS[i], "long": WEEKDAYS_PLURAL[i], "rev": float(wd_rev[i]),
                     "avg": float(wd_rev[i] / wd_days[i]) if wd_days[i] else 0.0} for i in range(7)]
    A["hours"] = None
    if has.get("time"):
        hr_rev = np.bincount(recs["hr"], weights=recs["rev"], minlength=24)
        hr_n = np.bincount(orders["t"].dt.hour, minlength=24)
        A["hours"] = [{"h": h, "rev": float(hr_rev[h]), "orders": int(hr_n[h])} for h in range(24)]
    A["month_of_year"] = None
    if last_c >= 11:
        s = np.zeros(12)
        c = np.zeros(12)
        for i in range(last_c + 1):
            k = (m0 + i) % 12
            s[k] += m_rev[i]
            c[k] += 1
        avgs = np.divide(s, c, out=np.zeros(12), where=c > 0)
        avg_all = avgs[c > 0].mean()
        A["month_of_year"] = [{"name": MONTHS[k], "long": MONTHS_LONG[k], "avg": float(avgs[k]),
                               "idx": float(avgs[k] / avg_all) if c[k] and avg_all else 0.0} for k in range(12)]
    A["daily"] = {"d0": d0, "values": daily, "base": None}

    # ---------- anomalies: robust z-score vs same weekday in the surrounding six weeks ----------
    A["anomalies"] = []
    if nD >= 56:
        stack = []
        for k in range(-6, 7):
            if k == 0:
                continue
            sh = np.full(nD, np.nan)
            off = 7 * k
            if off > 0:
                sh[:-off] = daily[off:]
            else:
                sh[-off:] = daily[:off]
            stack.append(sh)
        base = np.nanmedian(np.vstack(stack), axis=0)
        resid = daily - base
        mad = float(np.median(np.abs(resid)))
        if not mad:
            mad = float(np.mean(np.abs(resid))) or 1.0
        z = 0.6745 * resid / mad
        flags = []
        for i in range(nD):
            x, b = daily[i], base[i]
            if abs(z[i]) >= 4 and b > 0 and ((z[i] > 0 and x > b * 1.6) or (z[i] < 0 and x < b * 0.5)):
                flags.append({"day": d0 + i, "i": i, "v": float(x), "base": float(b), "z": float(z[i])})
        flags.sort(key=lambda a: -abs(a["z"]))
        picked = []
        for f in flags:
            if len(picked) >= 8:
                break
            if any(abs(p["day"] - f["day"]) <= 1 for p in picked):
                continue
            picked.append(f)
        key = "p" if has.get("product") else "cat" if has.get("category") else "ch" if has.get("channel") else None
        for f in picked:
            f["kind"] = "spike" if f["z"] > 0 else "dip"
            f["driver"] = None
            if key and f["v"] > 0:
                day_rows = recs[recs["day"] == f["day"]]
                if len(day_rows):
                    tops = day_rows.groupby(key)["rev"].sum()
                    f["driver"] = {"name": tops.idxmax(), "share": float(tops.max()) / f["v"]}
        A["anomalies"] = sorted(picked, key=lambda a: a["day"])
        A["daily"]["base"] = base

    # ---------- discount levels ----------
    A["discount"] = None
    if has.get("discount"):
        buckets = [("No discount", -1, 0.0001), ("1–10%", 0.0001, 0.1001), ("10–20%", 0.1001, 0.2001),
                   ("20–30%", 0.2001, 0.3001), ("Over 30%", 0.3001, 2)]
        rr = recs[recs["rate"].notna()]
        out = []
        for name, lo, hi in buckets:
            b = rr[(rr["rate"] > lo) & (rr["rate"] <= hi)]
            if not len(b):
                continue
            pm = b["prof"].notna()
            prv = float(b.loc[pm, "rev"].sum())
            out.append({"name": name, "rev": float(b["rev"].sum()),
                        "share": float(b["rev"].sum()) / rev_total if rev_total else 0.0, "rows": int(len(b)),
                        "margin": float(b.loc[pm, "prof"].sum()) / prv if prv else float("nan")})
        A["discount"] = out
    return A
