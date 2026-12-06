"""Plotly figures styled with the oxblood / peach / espresso palette."""
from __future__ import annotations

import math
from datetime import datetime, timedelta

import plotly.graph_objects as go

from .analysis import segment_for
from .forecast import forecast
from .formatting import money, month_label, month_short, num, pct
from .theme import FONT_BODY, FONT_MONO, Palette, mix, rgba

EPOCH = datetime(1970, 1, 1)


def _base(fig: go.Figure, p: Palette, height: int = 300, legend: bool = False) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=6, r=10, t=18, b=6),
        paper_bgcolor=p.surface,
        plot_bgcolor=p.surface,
        font=dict(family=FONT_BODY, color=p.fg2, size=12),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="top", y=-0.14, x=0, font=dict(color=p.fg2, size=12),
                    bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor=p.fg, font=dict(color=p.bg, family=FONT_BODY, size=12), bordercolor=p.fg),
        bargap=0.34,
        barcornerradius=3,
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=p.line_strong, ticks="", automargin=True,
                     tickfont=dict(family=FONT_MONO, size=10.5, color=p.fg3), fixedrange=True)
    fig.update_yaxes(gridcolor=p.line, zeroline=True, zerolinecolor=p.line_strong, zerolinewidth=1, ticks="", automargin=True,
                     tickfont=dict(family=FONT_MONO, size=10.5, color=p.fg3), fixedrange=True)
    return fig


def _money_axis(fig, sym: str):
    fig.update_yaxes(tickprefix=sym, tickformat="~s")


def trend_chart(A: dict, metric: str, p: Palette, sym: str) -> go.Figure:
    """Monthly line with the last complete month labelled and a 3-month forecast band."""
    vals = list(A["series"][metric])
    n, last_c, partial, m0 = len(vals), A["last_c"], A["partial"], A["m0"]
    is_money = metric != "orders"
    fmt = (lambda v: money(v, sym)) if is_money else num
    fc_obj = None if metric == "aov" else forecast(vals[:last_c + 1], m0, 3)
    fc = fc_obj["points"] if fc_obj else []
    labels = [month_short(m0 + i) for i in range(n + len(fc))]
    longs = [month_label(m0 + i) for i in range(n + len(fc))]
    fig = go.Figure()
    if last_c >= 0:
        hover = []
        for i in range(last_c + 1):
            ch = (vals[i] - vals[i - 1]) / abs(vals[i - 1]) if i and vals[i - 1] else float("nan")
            hover.append(f"<b>{longs[i]}</b><br>{money(vals[i], sym, True) if is_money else f'{round(vals[i]):,}'}"
                         + (f"<br>{pct(ch, 1, True)} vs prior month" if math.isfinite(ch) else ""))
        fig.add_trace(go.Scatter(
            x=labels[:last_c + 1], y=vals[:last_c + 1], mode="lines", name="Actual",
            line=dict(color=p.s1, width=2), fill="tozeroy", fillcolor=rgba(p.s1, 0.12),
            customdata=hover, hovertemplate="%{customdata}<extra></extra>"))
    if partial and n >= 2:
        fig.add_trace(go.Scatter(
            x=labels[n - 2:n], y=vals[n - 2:n], mode="lines+markers", name="Partial month", showlegend=False,
            line=dict(color=p.s1, width=2, dash="dot"),
            marker=dict(size=[0, 9], color=p.surface, line=dict(color=p.s1, width=2)),
            customdata=["", f"<b>{longs[n - 1]}</b> (partial month)<br>{fmt(vals[n - 1])}"],
            hovertemplate="%{customdata}<extra></extra>"))
    if fc and last_c >= 0:
        bx = [labels[last_c]] + labels[n:]
        fig.add_trace(go.Scatter(x=bx, y=[vals[last_c]] + [f["hi"] for f in fc], mode="lines",
                                 line=dict(width=0), hoverinfo="skip", showlegend=False))
        fig.add_trace(go.Scatter(x=bx, y=[vals[last_c]] + [f["lo"] for f in fc], mode="lines", name="80% range",
                                 line=dict(width=0), fill="tonexty", fillcolor=rgba(p.s2, 0.25), hoverinfo="skip"))
        fig.add_trace(go.Scatter(
            x=bx, y=[vals[last_c]] + [f["v"] for f in fc], mode="lines+markers", name="Forecast",
            line=dict(color=p.s2, width=2, dash="dash"),
            marker=dict(size=[0] * len(fc) + [9], color=p.surface, line=dict(color=p.s2, width=2)),
            customdata=[""] + [f"<b>{longs[n + k]}</b> (forecast)<br>{fmt(f['v'])}<br>80% range {fmt(f['lo'])}–{fmt(f['hi'])}"
                               for k, f in enumerate(fc)],
            hovertemplate="%{customdata}<extra></extra>"))
    if last_c >= 0:
        fig.add_trace(go.Scatter(x=[labels[last_c]], y=[vals[last_c]], mode="markers+text", showlegend=False,
                                 marker=dict(size=10, color=p.s1, line=dict(color=p.surface, width=2)),
                                 text=[fmt(vals[last_c])], textposition="top left",
                                 textfont=dict(color=p.fg, size=12, family=FONT_BODY), hoverinfo="skip"))
    _base(fig, p, 320, legend=True)
    fig.update_xaxes(categoryorder="array", categoryarray=labels, nticks=10)
    fig.update_layout(hovermode="closest")
    if is_money:
        _money_axis(fig, sym)
    return fig


def bar_chart(labels, values, p: Palette, hover, value_fmt, money_sym: str | None = None,
              highlight_max: bool = True, height: int = 260) -> go.Figure:
    """Single-series bars; the largest is solid oxblood and labelled, the rest recede."""
    hi = max(range(len(values)), key=lambda i: values[i]) if values else -1
    colors = [p.s1 if (i == hi or not highlight_max) else mix(p.s1, p.surface, 0.62) for i in range(len(values))]
    text = [value_fmt(v) if i == hi else "" for i, v in enumerate(values)]
    fig = go.Figure(go.Bar(x=labels, y=values, marker=dict(color=colors, line=dict(width=0)), text=text,
                           textposition="outside", textfont=dict(color=p.fg, size=12), cliponaxis=False,
                           customdata=hover, hovertemplate="%{customdata}<extra></extra>"))
    _base(fig, p, height)
    if money_sym is not None:
        _money_axis(fig, money_sym)
    fig.update_yaxes(range=[0, max(values or [1]) * 1.15 or 1])
    return fig


def new_vs_returning(A: dict, p: Palette, sym: str) -> go.Figure:
    labels = [month_short(m) for m in A["months"]]
    ret, new, nc = A["series"]["ret_rev"], A["series"]["new_rev"], A["series"]["new_customers"]
    hover = []
    for i, m in enumerate(A["months"]):
        t = ret[i] + new[i]
        hover.append(f"<b>{month_label(m)}</b>{' (partial)' if A['partial'] and i == len(labels) - 1 else ''}"
                     f"<br>Returning {money(ret[i], sym, True)}<br>New {money(new[i], sym, True)}"
                     f" ({pct(new[i] / t, 0) if t else '—'})<br>{num(nc[i])} new customers")
    fig = go.Figure()
    fig.add_trace(go.Bar(x=labels, y=list(ret), name="Returning", marker=dict(color=p.s1, line=dict(color=p.surface, width=1)),
                         customdata=hover, hovertemplate="%{customdata}<extra></extra>"))
    fig.add_trace(go.Bar(x=labels, y=list(new), name="New", marker=dict(color=p.s2, line=dict(color=p.surface, width=1)),
                         customdata=hover, hovertemplate="%{customdata}<extra></extra>"))
    _base(fig, p, 280, legend=True)
    fig.update_layout(barmode="stack", bargap=0.28)
    _money_axis(fig, sym)
    return fig


def pareto_chart(P: dict, p: Palette, item_word: str) -> go.Figure:
    xs = [c[0] for c in P["curve"]]
    ys = [c[1] for c in P["curve"]]
    hover = [""] + [f"Top {i} of {P['n']} {item_word}<br>{pct(ys[i], 1)} of revenue" for i in range(1, len(xs))]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color=p.fg3, width=1, dash="dot"),
                             hoverinfo="skip", name="Even split"))
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=p.s1, width=2), fill="tozeroy",
                             fillcolor=rgba(p.s1, 0.12), customdata=hover, hovertemplate="%{customdata}<extra></extra>",
                             name="Cumulative share"))
    x80 = P["pct80"]
    fig.add_shape(type="line", x0=0, x1=x80, y0=0.8, y1=0.8, line=dict(color=p.fg3, width=1, dash="dash"))
    fig.add_shape(type="line", x0=x80, x1=x80, y0=0, y1=0.8, line=dict(color=p.fg3, width=1, dash="dash"))
    fig.add_trace(go.Scatter(x=[x80], y=[0.8], mode="markers+text", text=[f"{P['n80']} of {P['n']} → 80%"],
                             textposition="bottom right", textfont=dict(color=p.fg, size=12),
                             marker=dict(size=10, color=p.s1, line=dict(color=p.surface, width=2)), hoverinfo="skip"))
    _base(fig, p, 280)
    fig.update_xaxes(tickformat=".0%", range=[0, 1.02], title=dict(text=f"Share of {item_word}", font=dict(size=11, color=p.fg3)))
    fig.update_yaxes(tickformat=".0%", range=[0, 1.04])
    return fig


def rfm_heatmap(rfm: dict, p: Palette, sym: str) -> go.Figure:
    grid = rfm["grid"]
    mx = max(c["n"] for row in grid for c in row) or 1
    xs = [f"R{r}" for r in range(1, 6)]
    ys = [f"F{f}" for f in range(1, 6)]
    z, hover = [], []
    fig = go.Figure()
    for f in range(1, 6):
        zr, hr = [], []
        for r in range(1, 6):
            c = grid[f - 1][r - 1]
            seg = segment_for(r, f)[0]
            zr.append(c["n"])
            hr.append(f"R{r} · F{f} — {seg}<br>{c['n']:,} customers · {money(c['rev'], sym)}")
            share = c["n"] / mx
            fig.add_annotation(x=f"R{r}", y=f"F{f}", showarrow=False,
                               text=f"<b>{c['n']}</b><br><span style='font-size:10px'>{seg}</span>",
                               font=dict(color=p.on_strong if share > 0.55 else p.fg, size=12))
        z.append(zr)
        hover.append(hr)
    fig.add_trace(go.Heatmap(x=xs, y=ys, z=z, customdata=hover, hovertemplate="%{customdata}<extra></extra>",
                             colorscale=[[0, mix(p.s1, p.surface, 0.9)], [1, p.s1]], showscale=False, xgap=3, ygap=3))
    _base(fig, p, 380)
    fig.update_xaxes(title=dict(text="Recency  (← bought long ago · bought recently →)", font=dict(size=11, color=p.fg3)),
                     linecolor=p.surface)
    fig.update_yaxes(title=dict(text="Frequency", font=dict(size=11, color=p.fg3)), showgrid=False, zeroline=False)
    return fig


def cohort_heatmap(cohorts: list, p: Palette) -> go.Figure:
    xs = [f"M+{k}" for k in range(1, 7)]
    ys = [f"{month_short(c['mi'])}  ({c['size']})" for c in cohorts]
    z = [[(v if v is not None else None) for v in c["ret"]] for c in cohorts]
    fig = go.Figure(go.Heatmap(
        x=xs, y=ys, z=z, zmin=0, zmax=0.6, colorscale=[[0, mix(p.s1, p.surface, 0.9)], [1, p.s1]], showscale=False,
        xgap=2, ygap=2, hoverongaps=False,
        hovertemplate="Cohort %{y}<br>%{x}: %{z:.0%} came back<extra></extra>"))
    for i, c in enumerate(cohorts):
        for k, v in enumerate(c["ret"]):
            if v is not None:
                fig.add_annotation(x=xs[k], y=ys[i], text=f"{round(v * 100)}%", showarrow=False,
                                   font=dict(size=11, color=p.on_strong if v / 0.6 > 0.55 else p.fg))
    _base(fig, p, 34 * len(cohorts) + 60)
    fig.update_yaxes(autorange="reversed", showgrid=False, zeroline=False)
    fig.update_xaxes(side="top", linecolor=p.surface)
    return fig


def daily_chart(A: dict, p: Palette, sym: str) -> go.Figure:
    d0 = A["daily"]["d0"]
    vals = list(A["daily"]["values"])
    xs = [EPOCH + timedelta(days=d0 + i) for i in range(len(vals))]
    fig = go.Figure()
    base = A["daily"]["base"]
    if base is not None:
        fig.add_trace(go.Scatter(x=xs, y=list(base), mode="lines", name="Typical for that weekday",
                                 line=dict(color=rgba(p.fg3, 0.7), width=1),
                                 hovertemplate="Typical " + sym + "%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=xs, y=vals, mode="lines", name="Daily revenue", line=dict(color=p.s1, width=1.3),
                             hovertemplate="%{x|%a %b %d, %Y}<br>" + sym + "%{y:,.0f}<extra></extra>"))
    for kind, color, label in (("spike", p.status_good, "Spike"), ("dip", p.status_bad, "Dip")):
        pts = [a for a in A["anomalies"] if a["kind"] == kind]
        if pts:
            fig.add_trace(go.Scatter(
                x=[xs[a["i"]] for a in pts], y=[a["v"] for a in pts], mode="markers", name=label,
                marker=dict(size=11, color=color, line=dict(color=p.surface, width=2)),
                customdata=[f"<b>{label}</b> · {money(a['v'], sym, True)} vs typical {money(a['base'], sym, True)}"
                            + (f"<br>Top item: {a['driver']['name']} ({pct(a['driver']['share'], 0)})" if a.get("driver") else "")
                            for a in pts],
                hovertemplate="%{x|%b %d, %Y}<br>%{customdata}<extra></extra>"))
    _base(fig, p, 300, legend=True)
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(showspikes=True, spikecolor=p.fg3, spikethickness=1, spikedash="dot", spikemode="across")
    _money_axis(fig, sym)
    return fig
