"""Turn analysis results into ranked, plain-English insights, each with a next step."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .formatting import MONTHS_LONG, day_label, money, num, pct, range_label


@dataclass
class Insight:
    tone: str  # good | warn | bad | info
    area: str
    score: float
    metric: str
    title: str
    body: str
    action: str


def _fin(v) -> bool:
    return v is not None and isinstance(v, (int, float)) and math.isfinite(v)


def _mean(a):
    a = [x for x in a if x is not None]
    return sum(a) / len(a) if a else float("nan")


def generate(A: dict, sym: str = "$") -> list[Insight]:
    out: list[Insight] = []
    if not A.get("n"):
        return out

    def M(v):
        return money(v, sym)

    def add(**kw):
        out.append(Insight(**kw))

    has, T, D, w, m0 = A["has"], A["totals"], A["delta"], A["win"], A["m0"]
    cur = range_label(m0 + w["cur"][0], m0 + w["cur"][1]) if w else ""
    prev = range_label(m0 + w["prev"][0], m0 + w["prev"][1]) if w else ""
    win_name = "the last 3 months" if w and w["w"] == 3 else "last month"

    # 1. momentum: prefer year-on-year when there is a year of history
    if w:
        y, s = D.get("revenue_yoy"), D["revenue"]
        if y and _fin(y["pct"]):
            main, vl = y, range_label(m0 + w["yoy"][0], m0 + w["yoy"][1])
        else:
            main, vl = s, prev
        g = main["pct"]
        if _fin(g):
            tone = "good" if g > 0.03 else "bad" if g < -0.03 else "info"
            body = f"{cur} brought in {M(main['cur'])}, against {M(main['prev'])} in {vl}."
            if y and _fin(s["pct"]):
                body += f" Sequentially (vs {prev}) revenue is {pct(s['pct'], 1, True)}"
                body += ", which looks like seasonality rather than a trend change." if (s["pct"] > 0) != (g > 0) else "."
            add(tone=tone, area="Growth", score=100, metric=pct(g, 1, True),
                title=f"Revenue is up {pct(g, 1)} in {win_name}" if g >= 0 else f"Revenue is down {pct(-g, 1)} in {win_name}",
                body=body,
                action="Check the growth drivers below and put more budget and stock behind them." if g >= 0
                else "Start with the biggest decliners below; check stock-outs, pricing and lost accounts.")

    # 2. drivers and decliners across every breakdown
    if w:
        cand = []
        for dk in ("category", "product", "region", "channel", "rep"):
            rows = A["dims"].get(dk)
            if not rows or len(rows) < 2:
                continue
            tot_prev = sum(max(0, r["prev"]) for r in rows) or 1
            tot_cur = sum(max(0, r["cur"]) for r in rows) or 1
            for r in rows:
                if r["name"] == "(none)" or max(r["prev"] / tot_prev, r["cur"] / tot_cur) < 0.02:
                    continue
                cand.append((dk, r, abs(r["diff"]) / tot_prev))
        up = sorted([c for c in cand if c[1]["diff"] > 0], key=lambda c: -c[1]["diff"])
        dn = sorted([c for c in cand if c[1]["diff"] < 0], key=lambda c: c[1]["diff"])
        used = set()
        for dk, r, imp in up[:4]:
            if len(used) >= 2 or dk in used or imp < 0.02:
                continue
            used.add(dk)
            g = r["growth"]
            act = ("Protect availability; feature it in bundles with slower products." if dk == "product"
                   else "Find out what this rep is doing differently and share it with the team." if dk == "rep"
                   else f"Shift spend and attention toward this {dk} while momentum holds.")
            add(tone="good", area="Driver", score=70 + min(25, imp * 100), metric="+" + M(r["diff"]),
                title=f"{r['name']} is pulling growth ({dk})",
                body=f"Revenue rose from {M(r['prev'])} to {M(r['cur'])} ({'new' if g == float('inf') else pct(g, 0, True)}) in {cur} compared with {prev}.",
                action=act)
        used_d = set()
        for dk, r, imp in dn[:5]:
            if len(used_d) >= 2 or dk in used_d or imp < 0.02:
                continue
            used_d.add(dk)
            act = ("Check stock, price versus competitors, and recent reviews for this product." if dk == "product"
                   else f"Look for lost accounts, stock gaps or coverage changes in this {dk}.")
            add(tone="bad" if r["growth"] < -0.25 else "warn", area="Decline", score=72 + min(25, imp * 100),
                metric="−" + M(-r["diff"]), title=f"{r['name']} is slipping ({dk})",
                body=f"Revenue fell from {M(r['prev'])} to {M(r['cur'])} ({pct(r['growth'], 0, True)}) in {cur} compared with {prev}.",
                action=act)

    # 3. forecast
    fc = A.get("forecast")
    if fc:
        f = fc["points"][0]
        last = A["series"]["revenue"][A["last_c"]]
        add(tone="info", area="Forecast", score=62, metric=M(f["v"]),
            title=f"{MONTHS_LONG[f['idx'] % 12]} is projected at about {M(f['v'])}",
            body=(f"Likely range {M(f['lo'])}–{M(f['hi'])} (80% band), from a linear trend"
                  f"{' with monthly seasonality' if fc['seasonal'] else ''} fitted to complete months. "
                  f"Last complete month: {M(last)}." + (" The current partial month is excluded." if A["partial"] else "")),
            action="Use the range, not the point, to plan stock and staffing.")

    # 4. concentration
    pi = A["pareto"].get("items")
    if pi:
        dn_ = "products" if A["pareto"]["items_dim"] == "product" else "categories"
        add(tone="warn" if pi["pct80"] < 0.25 else "info", area="Concentration",
            score=55 + (15 if pi["pct80"] < 0.25 else 0), metric=pct(pi["pct80"], 0),
            title=f"{pi['n80']} of {pi['n']} {dn_} make 80% of revenue",
            body=(f"That is {pct(pi['pct80'], 0)} of the range. The top 20% of {dn_} bring in {pct(pi['top20share'], 0)}"
                  + (", so sales are spread more evenly than the usual 80/20 rule." if pi["pct80"] > 0.3 else ".")),
            action="Never let these sell out. Review the long tail for products to cut or bundle." if pi["pct80"] < 0.25
            else "Revenue is diversified; prune the bottom performers to simplify stock.")
    pc = A["pareto"].get("customers")
    if pc and A["top_customers"]:
        t = A["top_customers"][0]
        if t["share"] >= 0.08:
            add(tone="bad" if t["share"] >= 0.15 else "warn", area="Risk", score=68 + t["share"] * 100,
                metric=pct(t["share"], 1), title=f"One customer is {pct(t['share'], 0)} of revenue",
                body=f"{t['id']} has spent {M(t['rev'])} across {t['n']} orders. Losing them would be felt immediately.",
                action="Assign an owner to this account and grow the next tier so no single customer carries this much.")
        add(tone="info", area="Customers", score=48, metric=pct(pc["top20share"], 0),
            title=f"Your top 20% of customers drive {pct(pc['top20share'], 0)} of revenue",
            body=f"{pc['n']:,} customers bought in this period; {pc['n80']:,} of them account for 80% of revenue.",
            action="Treat this group differently: priority service, early access, account reviews.")

    # 5. retention
    rfm = A.get("rfm")
    if rfm:
        seg = {s["name"]: s for s in rfm["segments"]}
        risk = [seg[n] for n in ("At risk", "Can’t lose them") if n in seg]
        rc = sum(s["count"] for s in risk)
        rr = sum(s["rev"] for s in risk)
        if rc:
            add(tone="warn", area="Retention", score=74 + min(20, rr / T["revenue"] * 60), metric=f"{rc:,}",
                title=f"{rc:,} once-regular customers have gone quiet",
                body=(f"They placed {sum(s['avg_orders'] * s['count'] for s in risk) / rc:.1f} orders on average and "
                      f"{M(rr)} in total, but haven’t bought in about {round(sum(s['avg_recency'] * s['count'] for s in risk) / rc)} days."),
                action="Run a win-back campaign this week, starting with the Can’t-lose-them group.")
        ch = seg.get("Champions")
        if ch:
            add(tone="good", area="Customers", score=50, metric=pct(ch["rev_share"], 0),
                title=f"Champions are {pct(ch['cust_share'], 0)} of customers and {pct(ch['rev_share'], 0)} of revenue",
                body=f"{ch['count']:,} customers buy often and recently, averaging {ch['avg_orders']:.1f} orders and {M(ch['avg_spend'])} each.",
                action=ch["action"])
    if _fin(T["repeat_rate"]):
        r = T["repeat_rate"]
        coh = A.get("cohorts") or []
        body = (f"On average {pct(_mean([c['ret'][0] for c in coh]), 0)} of new customers come back the following month."
                if coh else "Repeat purchasing is the cheapest growth lever you have.")
        add(tone="warn" if r < 0.2 else "info", area="Retention", score=64 if r < 0.2 else 40, metric=pct(r, 0),
            title=f"{pct(r, 0)} of customers have bought more than once", body=body,
            action="Add a post-purchase sequence and a second-order incentive to lift repeat rate." if r < 0.2
            else "Keep the repeat engine running; watch month-1 retention in the cohort table.")
    nc = D.get("new_customers")
    if nc and _fin(nc["pct"]) and abs(nc["pct"]) > 0.1:
        add(tone="good" if nc["pct"] > 0 else "warn", area="Acquisition", score=58, metric=pct(nc["pct"], 0, True),
            title=f"New-customer acquisition is {'up' if nc['pct'] > 0 else 'down'} {pct(abs(nc['pct']), 0)}",
            body=f"{num(nc['cur'])} first-time buyers in {cur} versus {num(nc['prev'])} in {prev}.",
            action="Make sure these new buyers get a reason to order again." if nc["pct"] > 0
            else "Review top-of-funnel spend and referral sources.")

    # 6. basket size
    ao = D.get("aov")
    if ao and _fin(ao["pct"]) and abs(ao["pct"]) >= 0.04:
        orders_note = f" Order count moved {pct(D['orders']['pct'], 1, True)} over the same period." if D.get("orders") else ""
        add(tone="good" if ao["pct"] > 0 else "warn", area="Basket", score=52, metric=pct(ao["pct"], 1, True),
            title=f"Average order value {'rose' if ao['pct'] > 0 else 'fell'} to {M(ao['cur'])}",
            body=f"From {M(ao['prev'])} in {prev}.{orders_note}",
            action="Bundles and upsells are working; keep testing price points." if ao["pct"] > 0
            else "Try bundles, free-shipping thresholds or add-on prompts at checkout.")

    # 7. margin
    if has.get("profit") and _fin(T["margin"]):
        losers = [p for p in A["dims"].get("product", []) if p["prof"] < 0 and p["share"] > 0.002]
        if losers:
            loss = sum(p["prof"] for p in losers)
            add(tone="bad", area="Margin", score=80, metric=M(loss),
                title=(losers[0]["name"] + " loses money") if len(losers) == 1 else f"{len(losers)} products lose money",
                body=", ".join(f"{p['name']} ({pct(p['margin'], 0)} margin)" for p in losers[:3]) + f". Combined profit: {M(loss)}.",
                action="Raise price, cut the discount, or renegotiate cost. Stop promoting until margin is positive.")
        md = D.get("margin")
        if md and _fin(md["diff"]) and abs(md["diff"]) >= 0.015:
            sign = "+" if md["diff"] > 0 else "−"
            add(tone="good" if md["diff"] > 0 else "warn", area="Margin", score=60,
                metric=f"{sign}{abs(md['diff']) * 100:.1f} pts",
                title=f"Gross margin {'improved' if md['diff'] > 0 else 'slipped'} to {pct(md['cur'], 1)}",
                body=f"From {pct(md['prev'], 1)} in {prev}.",
                action="Note what changed (mix, pricing) so it sticks." if md["diff"] > 0
                else "Check discount levels and the product mix shift toward lower-margin items.")
        cats = [c for c in A["dims"].get("category", []) if c["share"] > 0.05 and _fin(c["margin"])]
        if len(cats) >= 2:
            lo = min(cats, key=lambda c: c["margin"])
            hi = max(cats, key=lambda c: c["margin"])
            if hi["margin"] - lo["margin"] > 0.1:
                add(tone="info", area="Margin", score=46, metric=pct(hi["margin"], 0),
                    title=f"{hi['name']} earns the best margin; {lo['name']} the worst",
                    body=f"{hi['name']} keeps {pct(hi['margin'], 0)} of each sale as gross profit, against {pct(lo['margin'], 0)} for {lo['name']}.",
                    action=f"Steer promotions toward {hi['name']}; use {lo['name']} as a traffic driver, not a discount target.")

    # 8. discounts
    disc = A.get("discount") or []
    if len(disc) >= 2:
        none = next((d for d in disc if d["name"] == "No discount"), None)
        deep = [d for d in disc if d["name"] in ("20–30%", "Over 30%") and d["rows"] > 5]
        if none and deep and _fin(none["margin"]):
            dm = sum(d["margin"] * d["rev"] for d in deep) / (sum(d["rev"] for d in deep) or 1)
            ds = sum(d["share"] for d in deep)
            if none["margin"] - dm > 0.08:
                add(tone="warn", area="Discounts", score=66, metric=pct(ds, 0),
                    title=f"Deep discounts cut margin from {pct(none['margin'], 0)} to {pct(dm, 0)}",
                    body=f"Sales discounted by more than 20% are {pct(ds, 0)} of revenue.",
                    action="Cap discounts at 20% outside planned events, and check whether discounted orders actually add volume.")

    # 9. channel mix shift
    chn = A["dims"].get("channel")
    if w and chn and len(chn) >= 2:
        tc = sum(r["cur"] for r in chn)
        tp = sum(r["prev"] for r in chn)
        if tc and tp:
            r, d = max(((r, r["cur"] / tc - r["prev"] / tp) for r in chn), key=lambda x: abs(x[1]))
            if abs(d) >= 0.04:
                add(tone="info", area="Mix", score=47, metric=f"{'+' if d > 0 else '−'}{abs(d) * 100:.1f} pts",
                    title=f"{r['name']} {'gained' if d > 0 else 'lost'} share of revenue",
                    body=f"It now accounts for {pct(r['cur'] / tc, 0)} of sales, versus {pct(r['prev'] / tp, 0)} in {prev}.",
                    action="Check margins by channel before following the mix; growth in a low-margin channel can shrink profit.")

    # 10. seasonality and weekday rhythm
    moy = A.get("month_of_year")
    if moy:
        best = max(moy, key=lambda x: x["idx"])
        worst = min((x for x in moy if x["idx"]), key=lambda x: x["idx"])
        if best["idx"] > 1.15:
            add(tone="info", area="Seasonality", score=44, metric=pct(best["idx"] - 1, 0, True),
                title=f"{best['long']} is your peak month",
                body=f"It averages {pct(best['idx'] - 1, 0)} above a typical month; {worst['long']} is the quietest at {pct(1 - worst['idx'], 0)} below.",
                action=f"Lock in stock and staffing 6–8 weeks before {best['long']}, and plan a demand-builder for {worst['long']}.")
    wd = [x for x in A["weekday"] if x["avg"] > 0]
    if len(wd) >= 5:
        b = max(wd, key=lambda x: x["avg"])
        lo = min(wd, key=lambda x: x["avg"])
        if b["avg"] / lo["avg"] > 1.2:
            add(tone="info", area="Timing", score=36, metric=f"{b['avg'] / lo['avg']:.1f}×",
                title=f"{b['long']} are your busiest day",
                body=f"{b['long']} average {M(b['avg'])} a day, {b['avg'] / lo['avg']:.1f}× {lo['long']} ({M(lo['avg'])}).",
                action=f"Schedule launches and emails ahead of {b['long']}; use {lo['long']} for promotions that fill the gap.")

    # 11. the two strongest anomalies
    for a in sorted(A.get("anomalies") or [], key=lambda x: -abs(x["z"]))[:2]:
        x = a["v"] / a["base"] if a["base"] else 0
        drv = f" {a['driver']['name']} made up {pct(a['driver']['share'], 0)} of the day." if a.get("driver") else ""
        add(tone="good" if a["kind"] == "spike" else "warn", area="Anomaly", score=42 + min(15, abs(a["z"])),
            metric=f"{x:.1f}×" if a["kind"] == "spike" else pct(x - 1, 0, True),
            title=f"Unusual {a['kind']} on {day_label(a['day'])}",
            body=f"{M(a['v'])} in sales against a typical {M(a['base'])} for that weekday.{drv}",
            action="Find the cause (promo, mention, bulk order) and see if it can be repeated." if a["kind"] == "spike"
            else "Check for outages, stock-outs or data gaps on that day.")

    out.sort(key=lambda i: -i.score)
    return out


def briefing_text(A: dict, insights: list[Insight], source: str, sym: str = "$") -> str:
    """Plain-text briefing for copying into an email or chat."""
    T = A["totals"]
    lines = [
        f"Sales briefing — {source} ({day_label(int(A['min_t'].value // 86_400_000_000_000))} to "
        f"{day_label(int(A['max_t'].value // 86_400_000_000_000))})",
        "",
        f"Revenue {money(T['revenue'], sym, True)} · {T['orders']:,} orders · AOV {money(T['aov'], sym, True)}"
        + (f" · margin {pct(T['margin'], 1)}" if _fin(T["margin"]) else ""),
        "",
    ]
    labels = {"good": "Positive", "warn": "Watch", "bad": "Risk", "info": "Note"}
    for k, i in enumerate(insights, 1):
        lines += [f"{k}. [{labels[i.tone]}] {i.title}", f"   {i.body}", f"   Next step: {i.action}", ""]
    return "\n".join(lines)
