"""Revenue Lens — Streamlit app.

Run locally:   streamlit run app.py
"""
from __future__ import annotations

import html
import math
from pathlib import Path

import pandas as pd
import streamlit as st
from PIL import Image

import revenue_lens as rl
from revenue_lens import charts
from revenue_lens import theme as th
from revenue_lens.columns import ROLES
from revenue_lens.formatting import day_label, money, month_label, num, pct

ROOT = Path(__file__).parent
SAMPLE_PATH = ROOT / "data" / "sample_sales.csv"
LOGO_PATH = ROOT / "assets" / "logo.png"

st.set_page_config(page_title="Revenue Lens", page_icon=Image.open(LOGO_PATH), layout="wide",
                   initial_sidebar_state="expanded")

# ---------------------------------------------------------------- helpers
_ST_VERSION = tuple(int(x) for x in st.__version__.split(".")[:2] if x.isdigit())
_NEW_WIDTH_API = _ST_VERSION >= (1, 50)


def show_chart(fig, key: str):
    cfg = {"displayModeBar": False, "responsive": True}
    if _NEW_WIDTH_API:
        st.plotly_chart(fig, width="stretch", theme=None, config=cfg, key=key)
    else:
        st.plotly_chart(fig, use_container_width=True, theme=None, config=cfg, key=key)


def show_table(df: pd.DataFrame, **kw):
    if _NEW_WIDTH_API:
        st.dataframe(df, width="stretch", hide_index=True, **kw)
    else:
        st.dataframe(df, use_container_width=True, hide_index=True, **kw)


def theme_mode() -> str:
    try:
        t = st.context.theme.type  # Streamlit >= 1.46
        return "dark" if t == "dark" else "light"
    except AttributeError:
        return "light"


def money_column(label: str, sym: str):
    fmt = {"$": "dollar", "€": "euro"}.get(sym)
    if fmt:
        return st.column_config.NumberColumn(label, format=fmt)
    return st.column_config.NumberColumn(f"{label} ({sym.strip()})" if sym else label, format="localized")


E = html.escape


@st.cache_data(show_spinner=False)
def load_bytes(data: bytes, name: str):
    return rl.read_sales_file(data, name)


@st.cache_data(show_spinner=False)
def load_sample():
    return rl.read_sales_file(SAMPLE_PATH.read_bytes(), "Kettle & Crema sample")


@st.cache_data(show_spinner="Reading your data…")
def prepare(df: pd.DataFrame, mapping_items: tuple):
    return rl.normalize(df, dict(mapping_items))


@st.cache_data(show_spinner="Analyzing…")
def run_analysis(recs: pd.DataFrame, has_items: tuple, data_end, sym: str):
    A = rl.analyze(recs, dict(has_items), data_end)
    return A, rl.generate(A, sym)


TONE = {
    "good": ("Positive", '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 11l4-4 3 3 4-5"/></svg>'),
    "warn": ("Watch", '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M8 2.5l6 11H2z"/><path d="M8 7v3" stroke-linecap="round"/></svg>'),
    "bad": ("Risk", '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="8" cy="8" r="6"/><path d="M8 5v3.5"/></svg>'),
    "info": ("Note", '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="8" cy="8" r="6"/><path d="M8 7.5V11"/></svg>'),
}


def tone_chip(tone: str, label: str | None = None) -> str:
    name, icon = TONE[tone]
    return f'<span class="rl-tone {tone}">{icon}{E(label or name)}</span>'


def delta_chip(v, points: bool = False) -> str:
    if v is None or not math.isfinite(v):
        return '<span class="rl-delta flat">—</span>'
    cls = "up" if v > 0.0005 else "down" if v < -0.0005 else "flat"
    arrow = "▲" if cls == "up" else "▼" if cls == "down" else ""
    txt = f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v) * 100:.1f} pts" if points else pct(v, 1, True)
    return f'<span class="rl-delta {cls}">{arrow} {E(txt)}</span>'


def growth_html(g) -> str:
    if g == float("inf"):
        return '<span class="g-up">new</span>'
    if g is None or not math.isfinite(g):
        return '<span class="g-flat">—</span>'
    c = "g-up" if g > 0.02 else "g-down" if g < -0.02 else "g-flat"
    a = "▲ " if g > 0.02 else "▼ " if g < -0.02 else ""
    return f'<span class="{c}">{a}{E(pct(g, 0, True))}</span>'


def spark_svg(values, p: th.Palette, w: int = 64, h: int = 24) -> str:
    v = [float(x) for x in values if x is not None and math.isfinite(float(x))]
    if len(v) < 2:
        return ""
    lo, hi = min(v), max(v)
    r = hi - lo or 1
    pts = [((i / (len(v) - 1)) * (w - 4) + 2, h - 3 - (x - lo) / r * (h - 6)) for i, x in enumerate(v)]
    line = "L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    lx, ly = pts[-1]
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-hidden="true">'
            f'<path d="M2,{h - 1}L{line}L{w - 2},{h - 1}Z" fill="{th.rgba(p.s1, 0.13)}"/>'
            f'<path d="M{line}" fill="none" stroke="{p.s1}" stroke-width="1.5" stroke-linejoin="round"/>'
            f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="2.5" fill="{p.s1}"/></svg>')


# ---------------------------------------------------------------- data source (sidebar)
P = th.get(theme_mode())
st.markdown(th.app_css(P), unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### Your data")
    upload = st.file_uploader("Upload a sales file", type=["csv", "tsv", "txt", "xlsx", "xlsm", "json"],
                              help="One row per order line with a header row. Files are processed in memory and never stored.")
    with st.expander("Or paste rows"):
        pasted = st.text_area("Paste CSV or spreadsheet rows (header first)", height=140, key="paste",
                              label_visibility="collapsed",
                              placeholder="Order Date,Product,Quantity,Unit Price,Customer\n2026-03-01,Hand Grinder,1,89,C-1001")

is_sample = False
try:
    if upload is not None:
        raw, source = load_bytes(upload.getvalue(), upload.name)
        source_key = f"{upload.name}:{upload.size}"
    elif pasted and pasted.strip():
        raw, source = rl.read_delimited_text(pasted), "Pasted data"
        source_key = f"paste:{hash(pasted)}"
    else:
        raw, source = load_sample()
        source_key, is_sample = "sample", True
except Exception as exc:  # unreadable file: say why and fall back to the sample
    st.error(f"Could not read that file ({exc}). Check it has a header row, then try again.")
    raw, source = load_sample()
    source_key, is_sample = "sample", True

if raw.empty:
    st.error("That file has no rows to read. Check that the first row holds column names.")
    st.stop()

detected = rl.detect_columns(raw)
columns = list(raw.columns)
NONE = "— not in my data —"

with st.sidebar:
    with st.expander("Column mapping", expanded=False):
        st.caption("Detected from your headers and values. Change any that are wrong.")
        mapping = {}
        for role in ROLES:
            default = detected.mapping.get(role.key)
            opts = [NONE] + columns
            choice = st.selectbox(role.label + (" (required)" if role.required else ""), opts,
                                  index=opts.index(default) if default in opts else 0,
                                  key=f"map:{source_key}:{role.key}")
            mapping[role.key] = None if choice == NONE else choice

N = prepare(raw, tuple(sorted(mapping.items(), key=lambda kv: kv[0])))
if N.error:
    st.error(N.error + " Open **Column mapping** in the sidebar to fix it.")
    st.stop()

with st.sidebar:
    symbols = ["$", "€", "£", "¥", "₹", "R$", "kr", "CHF ", ""]
    detected_sym = N.currency or "$"
    if detected_sym not in symbols:
        symbols.insert(0, detected_sym)
    SYM = st.selectbox("Currency", symbols, index=symbols.index(detected_sym), key=f"cur:{source_key}",
                       format_func=lambda s: s.strip() or "None")
    st.markdown("### Filters")
    period = st.selectbox("Period", list(rl.PERIODS.keys()), key="period")
    recs_all = N.records

    def dim_filter(label: str, key: str, field: str):
        if not N.has.get(key):
            return None
        vals = sorted(recs_all[field].dropna().unique().tolist(), key=str)
        v = st.selectbox(label, ["All"] + vals[:300], key=f"f:{source_key}:{key}")
        return None if v == "All" else v

    f_cat = dim_filter("Category", "category", "cat")
    f_reg = dim_filter("Region", "region", "reg")
    f_ch = dim_filter("Channel", "channel", "ch")

recs = rl.apply_filters(recs_all, N.data_end, period, f_cat, f_reg, f_ch)
with st.sidebar:
    st.caption(f"{len(recs):,} of {len(recs_all):,} rows in view")

# ---------------------------------------------------------------- header
LOGO = (f'<svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true"><rect x="1" y="1" width="32" height="32" rx="7" fill="{P.peach}"/>'
        f'<path d="M8 24 L14 17 L19 21 L26 11" fill="none" stroke="#5A1521" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="26" cy="11" r="2.6" fill="#5A1521"/></svg>')
if len(recs):
    rng = f"{day_label(int(recs['day'].min()))} – {day_label(int(recs['day'].max()))}"
else:
    rng = "No rows match these filters"
st.html(f'<div class="rl-band">{LOGO}<div><h1>Revenue Lens</h1><div class="sub">{E(source)} · {E(rng)}</div></div></div>'
        + ('<div class="rl-note">You’re viewing <b>sample data</b> from Kettle &amp; Crema, a made-up coffee-gear shop. '
           'Upload a CSV or Excel export of your own sales in the sidebar to analyze it.</div>' if is_sample else ""))

if not len(recs):
    st.warning("No rows match these filters. Widen the period or clear a filter in the sidebar.")
    st.stop()

A, INSIGHTS = run_analysis(recs, tuple(sorted(N.has.items())), N.data_end, SYM)
M = lambda v: money(v, SYM)  # noqa: E731

tab_over, tab_mix, tab_cust, tab_time, tab_data = st.tabs(
    ["Overview", "Products & mix", "Customers", "Timing", "Data"])

# ---------------------------------------------------------------- overview
with tab_over:
    T, D = A["totals"], A["delta"]
    if INSIGHTS:
        top = INSIGHTS[0]
        st.html(f'<div class="rl-brief"><div><div class="rl-eyebrow">Briefing · data through {E(day_label(int(recs["day"].max())))}</div>'
                f'<h2>{E(top.title)}</h2><p>{E(top.body)} <b>Next step:</b> {E(top.action)}</p></div>'
                f'<div class="rl-big">{E(top.metric)}<small>{E(top.area)}</small></div></div>')
    S = A["series"]
    lc = A["last_c"] + 1
    kpis = [("Revenue", M(T["revenue"]), D.get("revenue", {}).get("pct"), False, S["revenue"], "")]
    kpis.append(("Orders", num(T["orders"]), D.get("orders", {}).get("pct"), False, S["orders"], ""))
    kpis.append(("Avg order value", M(T["aov"]), D.get("aov", {}).get("pct"), False, S["aov"], ""))
    if N.has["profit"]:
        kpis.append(("Gross margin", pct(T["margin"], 1), D.get("margin", {}).get("diff"), True, S["margin"], ""))
    else:
        kpis.append(("Units sold", num(T["units"]), D.get("units", {}).get("pct"), False, S["units"], ""))
    if N.has["customer"]:
        kpis.append(("Customers", num(T["customers"]), D.get("customers", {}).get("pct"), False, S["customers"], ""))
        kpis.append(("Repeat customers", pct(T["repeat_rate"], 0), D.get("new_customers", {}).get("pct"), False,
                     S["new_customers"], "new buyers"))
    elif N.has["profit"]:
        kpis.append(("Gross profit", M(T["profit"]), D.get("profit", {}).get("pct"), False, S["profit"], ""))
    else:
        kpis.append(("Months covered", str(A["nM"]), None, False, S["revenue"], ""))
    w = A["win"]
    cap = (f"Changes compare {month_label(A['m0'] + w['cur'][0])}"
           + (f"–{month_label(A['m0'] + w['cur'][1])}" if w["w"] > 1 else "")
           + f" with {month_label(A['m0'] + w['prev'][0])}"
           + (f"–{month_label(A['m0'] + w['prev'][1])}" if w["w"] > 1 else "")) if w else "Not enough complete months to compare periods"
    tiles = "".join(
        f'<div class="rl-kpi"><div class="l">{E(lbl)}</div><div class="v">{E(val)}</div>'
        f'<div class="f"><span>{delta_chip(d, pts) if w else ""}{f" <span class=rl-cap>{E(c)}</span>" if c else ""}</span>'
        f'{spark_svg(list(s)[:lc] if s is not None else [], P)}</div></div>'
        for lbl, val, d, pts, s, c in kpis)
    st.html(f'<div class="rl-kcap"><span class="rl-eyebrow">Key numbers · {E(period.lower())}</span>'
            f'<span class="rl-eyebrow">{E(cap)}</span></div><div class="rl-kpis">{tiles}</div>')
    st.write("")

    left, right = st.columns([7, 5], gap="large")
    with left:
        with st.container(border=True):
            metrics = {"Revenue": "revenue", "Orders": "orders", "Avg order": "aov"}
            if N.has["profit"]:
                metrics["Profit"] = "profit"
            choice = st.radio("Metric", list(metrics), horizontal=True, label_visibility="collapsed", key=f"metric:{source_key}")
            st.markdown(f"**{choice} by month**")
            st.caption("Solid line is actual; dashed is a 3-month forecast with its 80% range")
            show_chart(charts.trend_chart(A, metrics[choice], P, SYM), "trend")
        mix_dims = [d for d in ("category", "channel", "region", "product") if len(A["dims"].get(d, [])) > 1][:2]
        if mix_dims:
            with st.container(border=True):
                st.markdown("**Where revenue comes from**")
                st.caption("Top contributors, with growth over the comparison window")
                cols = []
                for d in mix_dims:
                    rows = A["dims"][d][:6]
                    mx = rows[0]["rev"] or 1
                    body = "".join(
                        f'<div class="rl-row"><div class="nm" title="{E(str(r["name"]))}">{E(str(r["name"]))}'
                        f'<div class="tr"><div class="fi" style="width:{max(0, r["rev"] / mx * 100):.1f}%"></div></div></div>'
                        f'<div class="n">{E(M(r["rev"]))}</div><div class="n">{growth_html(r["growth"])}</div></div>'
                        for r in rows)
                    cols.append(f"<div><h5>By {d}</h5>{body}</div>")
                st.html(f'<div class="rl-mix">{"".join(cols)}</div>')
    with right:
        with st.container(border=True):
            st.markdown("**What the data says**")
            st.caption("Ranked by impact. Each comes with a next step.")
            groups = {
                "All": INSIGHTS,
                "Risks": [i for i in INSIGHTS if i.tone in ("bad", "warn")],
                "Positive": [i for i in INSIGHTS if i.tone == "good"],
                "Notes": [i for i in INSIGHTS if i.tone == "info"],
            }
            g = st.radio("Show", list(groups), horizontal=True, label_visibility="collapsed", key="insfilter",
                         format_func=lambda k: f"{k} {len(groups[k])}")
            items = groups[g]
            items = [i for i in items if i is not INSIGHTS[0]] if g == "All" else items
            show_all = st.toggle(f"Show all {len(items)}", value=False, key="insall") if len(items) > 6 else True
            shown = items if show_all else items[:6]
            lis = "".join(
                f'<li><div class="h">{tone_chip(i.tone)}<span class="rl-area">{E(i.area)}</span>'
                f'<span class="rl-metric">{E(i.metric)}</span></div><h4>{E(i.title)}</h4>'
                f'<p>{E(i.body)}</p><p class="a"><b>Next step</b>{E(i.action)}</p></li>' for i in shown)
            st.html(f'<ul class="rl-ins">{lis or "<li><p>Nothing in this group for the current filters.</p></li>"}</ul>')
            st.download_button("Download briefing (.txt)", rl.briefing_text(A, INSIGHTS, source, SYM),
                               file_name="sales-briefing.txt", mime="text/plain")

# ---------------------------------------------------------------- products & mix
DIM_LABELS = {"product": "Product", "category": "Category", "region": "Region", "channel": "Channel", "rep": "Sales rep"}
with tab_mix:
    dims = [k for k in DIM_LABELS if N.has.get(k)]
    if not dims:
        st.info("Map a product, category, region, channel or rep column in the sidebar to see the mix.")
    else:
        with st.container(border=True):
            st.markdown("**Revenue breakdown**")
            st.caption("Growth compares the latest window with the one before it (complete months only)")
            dk = st.radio("Breakdown", dims, format_func=DIM_LABELS.get, horizontal=True,
                          label_visibility="collapsed", key=f"dim:{source_key}")
            rows = A["dims"][dk]
            lcm = A["last_c"] + 1
            df = pd.DataFrame({
                "Name": [str(r["name"]) for r in rows],
                "Revenue": [r["rev"] for r in rows],
                "Share": [r["share"] for r in rows],
                "Growth": [None if not math.isfinite(r["growth"]) else r["growth"] for r in rows],
                "Margin": [None if not math.isfinite(r["margin"]) else r["margin"] for r in rows],
                "Units": [r["q"] for r in rows],
                "Orders": [r["orders"] for r in rows],
                "Customers": [r["customers"] for r in rows],
                "Monthly trend": [r["spark"][:lcm] for r in rows],
            })
            if not N.has["profit"]:
                df = df.drop(columns="Margin")
            if not N.has["customer"]:
                df = df.drop(columns="Customers")
            max_share = float(df["Share"].max() or 1)
            show_table(df, height=min(38 * len(df) + 40, 560), column_config={
                "Revenue": money_column("Revenue", SYM),
                "Share": st.column_config.ProgressColumn("Share", format="percent", min_value=0.0, max_value=max_share),
                "Growth": st.column_config.NumberColumn("Growth", format="percent", help="New items show as blank"),
                "Margin": st.column_config.NumberColumn("Margin", format="percent"),
                "Units": st.column_config.NumberColumn("Units", format="localized"),
                "Orders": st.column_config.NumberColumn("Orders", format="localized"),
                "Customers": st.column_config.NumberColumn("Customers", format="localized"),
                "Monthly trend": st.column_config.LineChartColumn("Monthly trend", width="medium"),
            })
        c1, c2 = st.columns(2, gap="large")
        with c1:
            with st.container(border=True):
                PI = A["pareto"].get("items")
                word = "products" if A["pareto"].get("items_dim") == "product" else "categories"
                st.markdown("**Revenue concentration**")
                st.caption(f"Cumulative share of revenue as you add {word}, largest first")
                if PI:
                    show_chart(charts.pareto_chart(PI, P, word), "pareto")
                    st.caption(f"Top 20% of {word} bring in {pct(PI['top20share'], 0)} of revenue. "
                               f"The single largest is {pct(PI['top1share'], 1)}.")
                else:
                    st.caption("Needs at least three products or categories.")
        with c2:
            with st.container(border=True):
                if A.get("discount"):
                    st.markdown("**Discounts and margin**")
                    st.caption("Revenue and gross margin by discount level")
                    dd = pd.DataFrame({
                        "Discount": [d["name"] for d in A["discount"]],
                        "Revenue": [d["rev"] for d in A["discount"]],
                        "Share": [d["share"] for d in A["discount"]],
                        "Rows": [d["rows"] for d in A["discount"]],
                        "Margin": [None if not math.isfinite(d["margin"]) else d["margin"] for d in A["discount"]],
                    })
                    show_table(dd, column_config={
                        "Revenue": money_column("Revenue", SYM),
                        "Share": st.column_config.ProgressColumn("Share", format="percent", min_value=0.0, max_value=1.0),
                        "Margin": st.column_config.NumberColumn("Margin", format="percent"),
                    })
                else:
                    dk2 = "channel" if "channel" in A["dims"] else "region" if "region" in A["dims"] else None
                    if dk2:
                        rr = A["dims"][dk2][:8]
                        st.markdown(f"**Revenue by {dk2}**")
                        show_chart(charts.bar_chart([str(r["name"])[:14] for r in rr], [r["rev"] for r in rr], P,
                                                    [f"{r['name']}<br>{money(r['rev'], SYM, True)} · {pct(r['share'], 1)}" for r in rr],
                                                    M, SYM), "mixbars")
                    else:
                        st.caption("Add a discount column to see how discounting affects margin.")

# ---------------------------------------------------------------- customers
with tab_cust:
    if not N.has["customer"]:
        st.info("Customer segments, cohorts and repeat rate need a customer ID or name. Map one under Column mapping.")
    else:
        c1, c2 = st.columns([5, 7], gap="large")
        with c1:
            with st.container(border=True):
                st.markdown("**RFM map**")
                st.caption("Customers scored 1–5 on how recently (R) and how often (F) they buy. Darker means more customers.")
                if A["rfm"]:
                    show_chart(charts.rfm_heatmap(A["rfm"], P, SYM), "rfm")
                else:
                    st.caption("Needs at least 20 customers.")
        with c2:
            with st.container(border=True):
                st.markdown("**Segments and what to do**")
                st.caption("Sorted by revenue contributed")
                if A["rfm"]:
                    sg = A["rfm"]["segments"]
                    show_table(pd.DataFrame({
                        "Segment": [s["name"] for s in sg],
                        "Customers": [s["count"] for s in sg],
                        "Revenue": [s["rev"] for s in sg],
                        "Revenue share": [s["rev_share"] for s in sg],
                        "Avg orders": [round(s["avg_orders"], 1) for s in sg],
                        "Days since last order": [round(s["avg_recency"]) for s in sg],
                        "Next step": [s["action"] for s in sg],
                    }), column_config={
                        "Revenue": money_column("Revenue", SYM),
                        "Revenue share": st.column_config.ProgressColumn("Revenue share", format="percent", min_value=0.0, max_value=1.0),
                        "Next step": st.column_config.TextColumn("Next step", width="large"),
                    })
        c3, c4 = st.columns([7, 5], gap="large")
        with c3:
            with st.container(border=True):
                st.markdown("**New vs returning revenue**")
                st.caption("Revenue from customers in their first month, against everyone else")
                show_chart(charts.new_vs_returning(A, P, SYM), "nvr")
        with c4:
            with st.container(border=True):
                st.markdown("**Customer base**")
                PC = A["pareto"].get("customers")
                st.html('<div class="rl-stats">'
                        f'<span><b>{E(num(T["customers"]))}</b>customers</span>'
                        f'<span><b>{E(pct(T["repeat_rate"], 0))}</b>bought again</span>'
                        f'<span><b>{E(M(T["rev_per_customer"]))}</b>revenue each</span>'
                        + (f'<span><b>{E(pct(PC["top20share"], 0))}</b>from top 20%</span>' if PC else "") + "</div>")
                st.markdown("**Cohort retention**")
                st.caption("Share of each month's new customers who ordered again 1–6 months later")
                if A["cohorts"]:
                    show_chart(charts.cohort_heatmap(A["cohorts"], P), "cohorts")
                else:
                    st.caption("Needs at least three months of customer data.")
        with st.container(border=True):
            st.markdown("**Top customers**")
            st.caption("By revenue in the selected period")
            tc = A["top_customers"]
            show_table(pd.DataFrame({
                "Customer": [str(c["id"]) for c in tc],
                "Segment": [c["seg"] for c in tc],
                "Revenue": [c["rev"] for c in tc],
                "Share": [c["share"] for c in tc],
                "Orders": [c["n"] for c in tc],
                "First order": [c["first"].date() for c in tc],
                "Last order": [c["last"].date() for c in tc],
            }), column_config={
                "Revenue": money_column("Revenue", SYM),
                "Share": st.column_config.ProgressColumn("Share", format="percent", min_value=0.0,
                                                         max_value=max([c["share"] for c in tc] or [1])),
            })

# ---------------------------------------------------------------- timing
with tab_time:
    with st.container(border=True):
        st.markdown("**Daily revenue and unusual days**")
        st.caption("Each day is compared with the median of the same weekday over the surrounding six weeks")
        show_chart(charts.daily_chart(A, P, SYM), "daily")
        if A["anomalies"]:
            an = A["anomalies"]
            show_table(pd.DataFrame({
                "Date": [day_label(a["day"]) for a in an],
                "Type": ["Spike" if a["kind"] == "spike" else "Dip" for a in an],
                "Revenue": [a["v"] for a in an],
                "Typical": [a["base"] for a in an],
                "Difference": [f"{a['v'] / a['base']:.1f}×" if a["base"] else "—" for a in an],
                "Biggest contributor": [f"{a['driver']['name']} ({pct(a['driver']['share'], 0)} of the day)" if a.get("driver") else "—" for a in an],
            }), column_config={"Revenue": money_column("Revenue", SYM), "Typical": money_column("Typical", SYM)})
        else:
            st.caption("No days stood far outside their normal range." if len(A["daily"]["values"]) >= 56
                       else "Anomaly detection needs at least 8 weeks of data.")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        with st.container(border=True):
            st.markdown("**Average revenue by weekday**")
            st.caption("Total revenue divided by how many of each weekday fall in the period")
            wd = A["weekday"]
            show_chart(charts.bar_chart([d["name"] for d in wd], [d["avg"] for d in wd], P,
                                        [f"<b>{d['long']}</b><br>{money(d['avg'], SYM, True)} per day on average" for d in wd],
                                        M, SYM), "weekday")
    with c2:
        with st.container(border=True):
            moy = A["month_of_year"]
            if moy:
                st.markdown("**Seasonality by month**")
                st.caption("Average revenue for each calendar month across complete years")
                show_chart(charts.bar_chart([m["name"] for m in moy], [m["avg"] for m in moy], P,
                                            [f"<b>{m['long']}</b><br>{money(m['avg'], SYM, True)} on average"
                                             + (f"<br>{pct(m['idx'] - 1, 0, True)} vs a typical month" if m["idx"] else "") for m in moy],
                                            M, SYM), "moy")
            elif A["hours"]:
                st.markdown("**Orders by hour of day**")
                h = A["hours"]
                show_chart(charts.bar_chart([f"{x['h']:02d}" for x in h], [x["orders"] for x in h], P,
                                            [f"<b>{x['h']:02d}:00–{x['h']:02d}:59</b><br>{x['orders']:,} orders" for x in h], num), "hours1")
            else:
                st.markdown("**Seasonality by month**")
                st.caption("Needs 12 complete months for seasonality, or order times for an hourly view.")
    if A["month_of_year"] and A["hours"]:
        with st.container(border=True):
            st.markdown("**Orders by hour of day**")
            st.caption("Count of orders placed in each hour")
            h = A["hours"]
            show_chart(charts.bar_chart([f"{x['h']:02d}" for x in h], [x["orders"] for x in h], P,
                                        [f"<b>{x['h']:02d}:00–{x['h']:02d}:59</b><br>{x['orders']:,} orders · {money(x['rev'], SYM, True)}" for x in h],
                                        num), "hours")

# ---------------------------------------------------------------- data
with tab_data:
    c1, c2 = st.columns([5, 7], gap="large")
    with c1:
        with st.container(border=True):
            st.markdown("**How the data was read**")
            notes = [f"{len(N.records):,} of {len(raw):,} rows used."] + N.notes
            if N.has["time"]:
                notes.append("Order times found, so an hourly view is available on the Timing tab.")
            st.html('<ul class="rl-notes">' + "".join(f"<li>{E(n)}</li>" for n in notes) + "</ul>")
            st.markdown("**What a good file looks like**")
            st.caption("One row per order line, with a header row. Recognised names include Order Date, Order ID, "
                       "Customer, Product, Category, Region, Channel, Sales Rep, Quantity, Unit Price, Revenue/Sales, "
                       "Discount, Cost and Profit. CSV, TSV, Excel (.xlsx) and JSON are supported.")
    with c2:
        with st.container(border=True):
            st.markdown("**Columns found**")
            used = {v: ROLES[[r.key for r in ROLES].index(k)].label for k, v in mapping.items() if v}
            prof = {p_.name: p_ for p_ in detected.profile}
            show_table(pd.DataFrame({
                "Column": columns,
                "Used as": [used.get(c, "ignored") for c in columns],
                "Example": [str(next((v for v in raw[c].head(20) if pd.notna(v) and str(v).strip()), "")) for c in columns],
                "Numeric": [prof[c].numeric_share if c in prof else None for c in columns],
            }), column_config={"Numeric": st.column_config.NumberColumn("Numeric", format="percent")})
    with st.container(border=True):
        st.markdown("**Preview**")
        st.caption("First 10 rows as loaded")
        show_table(raw.head(10).astype(str))
