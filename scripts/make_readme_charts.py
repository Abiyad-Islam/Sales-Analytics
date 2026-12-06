"""Rebuild the README charts in images/ from the sample dataset.

Run from the repo root:  python scripts/make_readme_charts.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import revenue_lens as rl  # noqa: E402
from revenue_lens.formatting import month_short  # noqa: E402
from revenue_lens.theme import LIGHT as P  # noqa: E402

OUT = ROOT / "images"
OUT.mkdir(exist_ok=True)
plt.rcParams.update({
    "figure.facecolor": P.surface, "axes.facecolor": P.surface, "savefig.facecolor": P.surface,
    "axes.edgecolor": P.line_strong, "axes.labelcolor": P.fg2, "text.color": P.fg,
    "xtick.color": P.fg3, "ytick.color": P.fg3, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": P.line, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "font.size": 10.5, "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
})
money_k = mt.FuncFormatter(lambda v, _: f"${v / 1000:,.0f}K")


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=150)
    plt.close(fig)
    print("wrote", name)


raw, _ = rl.read_sales_file((ROOT / "data" / "sample_sales.csv").read_bytes(), "sample")
N = rl.normalize(raw, rl.detect_columns(raw).mapping)
A = rl.analyze(N.records, N.has, N.data_end)

# 1. Monthly revenue with forecast
rev = A["series"]["revenue"]
months = A["months"]
fc = A["forecast"]["points"]
fig, ax = plt.subplots(figsize=(10, 4.2))
ax.plot(range(len(rev)), rev, color=P.s1, lw=2.4, marker="o", ms=4, label="Actual revenue")
fx = [len(rev) - 1] + [len(rev) + i for i in range(len(fc))]
ax.plot(fx, [rev[-1]] + [p["v"] for p in fc], color=P.s2, lw=2.2, ls="--", marker="o", ms=4, label="Forecast")
ax.fill_between(fx[1:], [p["lo"] for p in fc], [p["hi"] for p in fc], color=P.s2, alpha=0.22, lw=0, label="80% range")
labels = [month_short(m) for m in months] + [month_short(p["idx"]) for p in fc]
ax.set_xticks(range(0, len(labels), 2), labels[::2], rotation=45, ha="right")
ax.yaxis.set_major_formatter(money_k)
ax.set_title("Monthly revenue and 3-month forecast")
ax.legend(frameon=False, loc="upper left")
save(fig, "revenue_forecast.png")

# 2. Revenue and margin by category
cats = sorted(A["dims"]["category"], key=lambda d: d["rev"])
fig, ax = plt.subplots(figsize=(10, 3.8))
bars = ax.barh([c["name"] for c in cats], [c["rev"] for c in cats], color=P.s1)
for b, c in zip(bars, cats):
    ax.text(b.get_width(), b.get_y() + b.get_height() / 2, f"  {c['share']:.0%} of revenue · {c['margin']:.0%} margin",
            va="center", color=P.fg2, fontsize=9.5)
ax.xaxis.set_major_formatter(money_k)
ax.set_xlim(0, max(c["rev"] for c in cats) * 1.45)
ax.grid(axis="y", visible=False)
ax.set_title("Revenue and gross margin by category")
save(fig, "category_margin.png")

# 3. Customer segments (RFM)
segs = sorted(A["rfm"]["segments"], key=lambda s: s["rev_share"])
fig, ax = plt.subplots(figsize=(10, 4.4))
y = range(len(segs))
ax.barh([i + 0.2 for i in y], [s["rev_share"] for s in segs], 0.4, color=P.s1, label="Share of revenue")
ax.barh([i - 0.2 for i in y], [s["cust_share"] for s in segs], 0.4, color=P.peach, label="Share of customers")
ax.set_yticks(list(y), [s["name"] for s in segs])
ax.xaxis.set_major_formatter(mt.PercentFormatter(1.0, decimals=0))
ax.grid(axis="y", visible=False)
ax.legend(frameon=False, loc="lower right")
ax.set_title("Customer segments (RFM): share of customers vs revenue")
save(fig, "rfm_segments.png")

# 4. Seasonality: month of year and weekday
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8), gridspec_kw={"width_ratios": [12, 7]})
moy = A["month_of_year"]
a1.bar([m["name"] for m in moy], [m["idx"] - 1 for m in moy],
       color=[P.s1 if m["idx"] >= 1 else P.s2 for m in moy])
a1.axhline(0, color=P.line_strong, lw=1)
a1.yaxis.set_major_formatter(mt.PercentFormatter(1.0, decimals=0))
a1.set_title("Month vs a typical month")
wd = A["weekday"]
a2.bar([d["name"] for d in wd], [d["avg"] for d in wd], color=P.s1)
a2.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"${v:,.0f}"))
a2.set_title("Average revenue per weekday")
save(fig, "seasonality.png")

# 5. Product concentration (Pareto)
items = sorted(A["dims"]["product"], key=lambda d: -d["rev"])
cum, run = [], 0.0
for it in items:
    run += it["share"]
    cum.append(run)
fig, ax = plt.subplots(figsize=(10, 4.2))
ax.bar(range(len(items)), [i["rev"] for i in items], color=P.s1)
ax.yaxis.set_major_formatter(money_k)
ax.set_xticks(range(len(items)), [i["name"] for i in items], rotation=35, ha="right", fontsize=9)
ax2 = ax.twinx()
ax2.plot(range(len(items)), cum, color=P.s2, lw=2.2, marker="o", ms=4)
ax2.axhline(0.8, color=P.fg3, ls=":", lw=1)
ax2.set_ylim(0, 1.05)
ax2.yaxis.set_major_formatter(mt.PercentFormatter(1.0, decimals=0))
ax2.grid(False)
ax2.spines["right"].set_visible(True)
ax.set_title("Product revenue and cumulative share (Pareto)")
save(fig, "product_pareto.png")
