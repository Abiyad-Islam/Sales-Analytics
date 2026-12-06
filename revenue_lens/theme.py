"""Oxblood, peach and espresso palette for light and dark modes.

The two chart series colours (oxblood s1, peach s2) were checked for colour-blind
separation and contrast against each mode's surface.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    mode: str
    bg: str
    surface: str
    surface2: str
    peach: str
    peach_soft: str
    line: str
    line_strong: str
    fg: str           # espresso text
    fg2: str
    fg3: str
    accent_ink: str   # oxblood used for text and highlights
    band: str         # oxblood masthead
    band2: str
    band_fg: str
    band_fg2: str
    s1: str           # chart series 1 (oxblood)
    s2: str           # chart series 2 (peach)
    on_strong: str
    good: str
    good_bg: str
    warn: str
    warn_bg: str
    bad: str
    bad_bg: str
    info: str
    info_bg: str
    status_good: str = "#0ca30c"
    status_bad: str = "#d03b3b"


LIGHT = Palette(
    mode="light", bg="#FCF4EE", surface="#FFFBF8", surface2="#F9E7DA", peach="#F3BE9C", peach_soft="#FBE4D4",
    line="#EDD7C8", line_strong="#D8B8A4", fg="#2C1810", fg2="#634539", fg3="#8E6E60", accent_ink="#7A1F2E",
    band="#5A1521", band2="#6E1C2A", band_fg="#FDEBDF", band_fg2="#EDB59A", s1="#A13646", s2="#E0895B",
    on_strong="#FFF5EE", good="#1D6E37", good_bg="#E2F0E3", warn="#865300", warn_bg="#FBEED0", bad="#A8202F",
    bad_bg="#F9DDDF", info="#634539", info_bg="#F4E5DA",
)

DARK = Palette(
    mode="dark", bg="#1A110D", surface="#231712", surface2="#2E1F18", peach="#E9A988", peach_soft="#3A271E",
    line="#3D2A21", line_strong="#5A4033", fg="#F7E6DA", fg2="#D5B9A8", fg3="#A68A79", accent_ink="#F0A592",
    band="#3F0F18", band2="#551522", band_fg="#FDEBDF", band_fg2="#E8AE93", s1="#B03A4C", s2="#CC7B4A",
    on_strong="#FFF5EE", good="#79D08F", good_bg="#1B2C1F", warn="#F0C055", warn_bg="#33270F", bad="#F4848F",
    bad_bg="#3B181D", info="#D5B9A8", info_bg="#2E1F18",
)

FONT_DISPLAY = '"Bricolage Grotesque", "Avenir Next", "Segoe UI", system-ui, sans-serif'
FONT_BODY = '"Instrument Sans", "Segoe UI", system-ui, -apple-system, sans-serif'
FONT_MONO = '"JetBrains Mono", ui-monospace, "SF Mono", Menlo, Consolas, monospace'


def get(mode: str | None) -> Palette:
    return DARK if mode == "dark" else LIGHT


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def mix(hex_a: str, hex_b: str, t: float) -> str:
    """Blend a -> b by t (0..1); used for heat-map cells."""
    a = [int(hex_a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(hex_b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def app_css(p: Palette) -> str:
    """Styles for the custom HTML blocks (masthead, KPI strip, insight list)."""
    return f"""
<style>
.rl-band {{ background:{p.band}; color:{p.band_fg}; border-radius:8px; padding:14px 18px; display:flex; align-items:center; gap:12px; flex-wrap:wrap; }}
.rl-band h1 {{ font-family:{FONT_DISPLAY}; font-size:24px; font-weight:700; margin:0; padding:0; color:{p.band_fg}; line-height:1.1; }}
.rl-band .sub {{ color:{p.band_fg2}; font-size:13px; margin-top:2px; }}
.rl-band svg {{ flex:none; }}
.rl-note {{ background:{p.band2}; color:{p.band_fg}; border-radius:6px; padding:8px 14px; font-size:13px; margin-top:8px; }}
.rl-note b {{ color:{p.peach}; font-weight:600; }}
.rl-brief {{ display:grid; grid-template-columns:minmax(0,1fr) auto; gap:8px 28px; align-items:end; padding:10px 0 18px; border-bottom:1px solid {p.line}; margin-bottom:14px; }}
.rl-eyebrow {{ font-family:{FONT_MONO}; font-size:11px; letter-spacing:.08em; text-transform:uppercase; color:{p.fg3}; }}
.rl-brief h2 {{ font-family:{FONT_DISPLAY}; font-size:clamp(24px,3.2vw,36px); font-weight:700; line-height:1.08; letter-spacing:-.02em; color:{p.accent_ink}; margin:8px 0 0; padding:0; max-width:24ch; }}
.rl-brief p {{ color:{p.fg2}; margin:10px 0 0; max-width:68ch; font-size:15px; }}
.rl-brief p b {{ color:{p.accent_ink}; font-weight:600; }}
.rl-big {{ font-family:{FONT_DISPLAY}; font-weight:700; font-size:clamp(32px,4.6vw,56px); line-height:1; letter-spacing:-.03em; color:{p.fg}; text-align:right; }}
.rl-big small {{ display:block; font-family:{FONT_MONO}; font-size:11px; letter-spacing:.06em; text-transform:uppercase; color:{p.fg3}; font-weight:400; margin-top:6px; }}
@media (max-width:640px) {{ .rl-brief {{ grid-template-columns:1fr; }} .rl-big {{ text-align:left; }} }}
.rl-kcap {{ display:flex; justify-content:space-between; flex-wrap:wrap; gap:4px 12px; margin-bottom:8px; }}
.rl-kpis {{ display:grid; grid-template-columns:repeat(6,minmax(0,1fr)); border:1px solid {p.line}; border-radius:6px; background:{p.surface}; }}
.rl-kpi {{ padding:14px 16px 12px; border-left:1px solid {p.line}; min-width:0; }}
.rl-kpi:first-child {{ border-left:0; }}
@media (max-width:1100px) {{ .rl-kpis {{ grid-template-columns:repeat(3,minmax(0,1fr)); }} .rl-kpi:nth-child(4) {{ border-left:0; }} .rl-kpi:nth-child(n+4) {{ border-top:1px solid {p.line}; }} }}
@media (max-width:560px) {{ .rl-kpis {{ grid-template-columns:repeat(2,minmax(0,1fr)); }} .rl-kpi {{ border-left:0!important; border-top:1px solid {p.line}; }} .rl-kpi:nth-child(-n+2) {{ border-top:0; }} .rl-kpi:nth-child(even) {{ border-left:1px solid {p.line}!important; }} }}
.rl-kpi .l {{ font-size:12.5px; color:{p.fg2}; font-weight:500; }}
.rl-kpi .v {{ font-family:{FONT_DISPLAY}; font-size:26px; font-weight:650; letter-spacing:-.02em; line-height:1.15; color:{p.fg}; font-variant-numeric:tabular-nums; }}
.rl-kpi .f {{ display:flex; align-items:center; justify-content:space-between; gap:6px; min-height:26px; margin-top:4px; }}
.rl-delta {{ display:inline-flex; gap:3px; font-size:12px; font-weight:600; padding:1px 6px; border-radius:4px; white-space:nowrap; }}
.rl-delta.up {{ color:{p.good}; background:{p.good_bg}; }} .rl-delta.down {{ color:{p.bad}; background:{p.bad_bg}; }} .rl-delta.flat {{ color:{p.fg3}; background:{p.surface2}; }}
.rl-cap {{ font-size:11px; color:{p.fg3}; }}
.rl-ins {{ list-style:none; margin:0; padding:0; }}
.rl-ins li {{ padding:13px 0; border-top:1px solid {p.line}; }}
.rl-ins li:first-child {{ border-top:0; padding-top:2px; }}
.rl-ins .h {{ display:flex; align-items:center; gap:8px; flex-wrap:wrap; }}
.rl-tone {{ display:inline-flex; align-items:center; gap:4px; font-size:11.5px; font-weight:600; padding:1px 7px 1px 5px; border-radius:4px; white-space:nowrap; }}
.rl-tone svg {{ width:13px; height:13px; }}
.rl-tone.good {{ color:{p.good}; background:{p.good_bg}; }} .rl-tone.warn {{ color:{p.warn}; background:{p.warn_bg}; }}
.rl-tone.bad {{ color:{p.bad}; background:{p.bad_bg}; }} .rl-tone.info {{ color:{p.info}; background:{p.info_bg}; }}
.rl-area {{ font-family:{FONT_MONO}; font-size:11px; text-transform:uppercase; letter-spacing:.06em; color:{p.fg3}; }}
.rl-metric {{ margin-left:auto; font-family:{FONT_DISPLAY}; font-weight:650; font-size:16px; color:{p.fg}; font-variant-numeric:tabular-nums; }}
.rl-ins h4 {{ font-family:{FONT_BODY}; font-size:15.5px; font-weight:650; line-height:1.3; color:{p.fg}; margin:5px 0 3px; padding:0; }}
.rl-ins p {{ margin:0; color:{p.fg2}; font-size:13.5px; line-height:1.5; }}
.rl-ins p.a {{ color:{p.fg}; margin-top:3px; }}
.rl-ins p.a b {{ color:{p.accent_ink}; font-weight:600; margin-right:4px; }}
.rl-mix {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px 24px; }}
@media (max-width:640px) {{ .rl-mix {{ grid-template-columns:1fr; }} }}
.rl-mix h5 {{ font-size:13px; font-weight:600; color:{p.fg2}; margin:0 0 6px; padding:0; font-family:{FONT_BODY}; }}
.rl-row {{ display:grid; grid-template-columns:minmax(0,1fr) 72px 60px; gap:8px; align-items:center; font-size:13px; padding:5px 0; border-top:1px solid {p.line}; color:{p.fg}; }}
.rl-row .nm {{ overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
.rl-row .tr {{ height:5px; background:{p.surface2}; border-radius:2px; margin-top:4px; overflow:hidden; }}
.rl-row .fi {{ height:100%; background:{p.s1}; }}
.rl-row .n {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
.g-up {{ color:{p.good}; font-weight:600; }} .g-down {{ color:{p.bad}; font-weight:600; }} .g-flat {{ color:{p.fg3}; }}
.rl-stats {{ display:flex; flex-wrap:wrap; gap:6px 24px; font-size:13px; color:{p.fg2}; margin:4px 0 12px; }}
.rl-stats b {{ display:block; font-family:{FONT_DISPLAY}; font-size:20px; font-weight:650; color:{p.fg}; }}
.rl-notes {{ margin:0; padding-left:18px; color:{p.fg2}; }}
.rl-notes li {{ margin:4px 0; }}
[data-testid="stTabs"] button p {{ font-weight:600; }}
</style>
"""
