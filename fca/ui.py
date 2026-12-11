"""Sistema de diseño "Institutional Dark": componentes compartidos por todas las páginas.

Reglas:
- Todo texto que venga de los datos pasa por `esc()` antes de entrar al HTML,
  para que una celda del Excel no pueda inyectar código en la página.
- Los números se muestran con `.num` (JetBrains Mono, cifras tabulares) para que
  las columnas queden alineadas.
- Tono semántico: "pos" (favorable, esmeralda), "neg" (desfavorable, carmesí),
  "neutral". Ojo en renta fija: una suba de YTW o de spread es desfavorable para
  el tenedor, así que el que llama decide el tono, no el signo.
"""
from datetime import date
from html import escape

import pandas as pd
import streamlit as st

from fca.config import DECISION_COLORS, SEGMENT_COLORS, SEGMENT_LABELS, TOKENS

T = TOKENS

_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

:root {{
  --bg: {T['bg']}; --surface: {T['surface']}; --surface-2: {T['surface_2']}; --raised: {T['raised']};
  --border: {T['border']}; --border-strong: {T['border_strong']};
  --text: {T['text']}; --muted: {T['text_muted']}; --dim: {T['text_dim']};
  --gold: {T['gold']}; --amber: {T['amber']}; --steel: {T['steel']};
  --pos: {T['pos']}; --neg: {T['neg']};
  --f-ui: {T['font_ui']}; --f-mono: {T['font_mono']};
  --r: 6px; --r-sm: 4px; --ease: all .2s ease;
}}

/* ── Base de Streamlit ─────────────────────────────────────────────────── */
#MainMenu, footer, [data-testid="stDecoration"] {{ display: none; }}
.stApp {{ background: var(--bg); }}
[data-testid="stHeader"] {{ background: rgba(11,15,23,.92); backdrop-filter: blur(8px); border-bottom: 1px solid var(--border); }}
.block-container {{ padding: 4.25rem 2.25rem 3rem; max-width: 1720px; }}
.num, .fca-mono {{ font-family: var(--f-mono); font-variant-numeric: tabular-nums; font-feature-settings: "tnum" 1, "zero" 1; }}

/* Tabs tipo terminal: solo borde inferior activo */
[data-testid="stTabs"] [data-baseweb="tab-list"] {{ gap: 4px; border-bottom: 1px solid var(--border); }}
[data-testid="stTabs"] button[role="tab"] {{
  background: transparent; border-radius: 0; padding: 8px 14px; transition: var(--ease);
}}
[data-testid="stTabs"] button[role="tab"] p {{
  font-size: 12px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: var(--muted);
}}
[data-testid="stTabs"] button[role="tab"]:hover p {{ color: var(--text); }}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] p {{ color: var(--gold); }}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] {{ background: var(--gold); height: 2px; }}
[data-testid="stTabs"] [data-baseweb="tab-border"] {{ display: none; }}

/* Botones, enlaces y controles */
.stButton button, .stDownloadButton button, [data-testid="stPageLink"] a {{ transition: var(--ease); }}
.stButton button:hover, .stDownloadButton button:hover {{ border-color: var(--gold); color: var(--gold); }}
[data-testid="stPageLink"] a {{ border: 1px solid var(--border); border-radius: var(--r-sm); padding: 4px 10px; }}
[data-testid="stPageLink"] a:hover {{ border-color: var(--gold); background: rgba(212,175,55,.06); }}
[data-testid="stWidgetLabel"] p {{ font-size: 11px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }}
[data-testid="stExpander"] details {{ border: 1px solid var(--border); border-radius: var(--r); background: var(--surface); }}
[data-testid="stDataFrame"] {{ border: 1px solid var(--border); border-radius: var(--r); overflow: hidden; }}
[data-testid="stCaptionContainer"] {{ color: var(--dim); }}

/* Sidebar: panel de control */
[data-testid="stSidebar"] {{ border-right: 1px solid var(--border); }}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {{ padding-top: .5rem; }}

/* Tooltips de Vega con estilo terminal */
#vg-tooltip-element {{
  background: rgba(13,18,28,.97) !important; color: var(--text) !important;
  border: 1px solid var(--border-strong) !important; border-radius: var(--r-sm) !important;
  box-shadow: 0 8px 24px rgba(0,0,0,.45) !important; padding: 8px 10px !important;
  font-family: var(--f-mono) !important; font-size: 11.5px !important; font-variant-numeric: tabular-nums;
}}
#vg-tooltip-element table tr td.key {{ color: var(--muted) !important; text-align: left !important; padding-right: 14px !important; }}
#vg-tooltip-element table tr td.value {{ color: var(--text) !important; text-align: right !important; }}

/* ── Header de página ─────────────────────────────────────────────────── */
.fca-top {{
  display: flex; align-items: stretch; justify-content: space-between; gap: 16px; flex-wrap: wrap;
  border: 1px solid var(--border); border-radius: var(--r); background: linear-gradient(180deg, var(--surface) 0%, var(--surface-2) 100%);
  margin-bottom: 10px; overflow: hidden; position: relative;
}}
.fca-top::before {{ content: ''; position: absolute; inset: 0 auto 0 0; width: 3px; background: var(--gold); }}
.fca-top__brand {{ display: flex; align-items: center; gap: 16px; padding: 14px 20px 14px 22px; }}
.fca-logo {{ font-family: var(--f-ui); font-weight: 800; font-size: 20px; letter-spacing: .12em; color: var(--text); line-height: 1; }}
.fca-logo small {{ display: block; margin-top: 5px; font-size: 8.5px; font-weight: 600; letter-spacing: .32em; color: var(--gold); }}
.fca-top__divider {{ width: 1px; align-self: stretch; background: var(--border); }}
.fca-top__title h1 {{
  font-family: var(--f-ui) !important; font-size: 19px !important; font-weight: 700 !important; color: var(--text) !important;
  margin: 0 !important; padding: 0 !important; letter-spacing: -.01em; line-height: 1.2 !important;
}}
.fca-top__title p {{ margin: 4px 0 0; font-size: 12px; color: var(--muted); letter-spacing: .02em; }}
.fca-top__meta {{ display: flex; align-items: center; gap: 10px; padding: 14px 20px; flex-wrap: wrap; }}

/* ── Badges ───────────────────────────────────────────────────────────── */
.fca-badge {{
  display: inline-flex; align-items: center; gap: 6px; padding: 3px 8px; border-radius: 999px;
  font-family: var(--f-mono); font-size: 10.5px; font-weight: 600; letter-spacing: .04em; white-space: nowrap;
  border: 1px solid var(--border-strong); color: var(--muted); background: rgba(148,163,184,.06);
}}
.fca-badge--pos {{ color: var(--pos); border-color: rgba(16,185,129,.35); background: rgba(16,185,129,.08); }}
.fca-badge--neg {{ color: var(--neg); border-color: rgba(239,68,68,.35); background: rgba(239,68,68,.08); }}
.fca-badge--gold {{ color: var(--gold); border-color: rgba(212,175,55,.35); background: rgba(212,175,55,.08); }}
.fca-badge--steel {{ color: var(--steel); border-color: rgba(56,189,248,.35); background: rgba(56,189,248,.08); }}
.fca-badge--live::before {{ content: ''; width: 6px; height: 6px; border-radius: 50%; background: var(--pos); box-shadow: 0 0 0 3px rgba(16,185,129,.18); }}

/* ── Ticker strip ─────────────────────────────────────────────────────── */
.fca-strip {{
  display: flex; align-items: stretch; overflow-x: auto; scrollbar-width: thin;
  border: 1px solid var(--border); border-radius: var(--r); background: var(--surface-2); margin-bottom: 18px;
}}
.fca-strip__item {{ flex: 1 0 auto; min-width: 150px; padding: 9px 16px; border-right: 1px solid var(--border); }}
.fca-strip__item:last-child {{ border-right: 0; }}
.fca-strip__label {{ font-size: 10px; font-weight: 600; letter-spacing: .1em; text-transform: uppercase; color: var(--dim); }}
.fca-strip__row {{ display: flex; align-items: baseline; gap: 8px; margin-top: 3px; }}
.fca-strip__value {{ font-family: var(--f-mono); font-variant-numeric: tabular-nums; font-size: 15px; font-weight: 600; color: var(--text); }}
.fca-strip__delta {{ font-family: var(--f-mono); font-variant-numeric: tabular-nums; font-size: 11px; color: var(--muted); }}

/* ── KPI cards ────────────────────────────────────────────────────────── */
.fca-kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr)); gap: 10px; margin-bottom: 6px; }}
.fca-kpi {{
  position: relative; background: var(--surface); border: 1px solid var(--border); border-radius: var(--r);
  padding: 14px 16px 13px; transition: var(--ease); overflow: hidden;
}}
.fca-kpi::before {{ content: ''; position: absolute; inset: 0 0 auto 0; height: 2px; background: var(--accent, var(--gold)); opacity: .9; }}
.fca-kpi:hover {{ border-color: var(--border-strong); transform: translateY(-1px); }}
.fca-kpi__label {{ font-size: 10.5px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }}
.fca-kpi__value {{
  font-family: var(--f-mono); font-variant-numeric: tabular-nums; font-size: 26px; font-weight: 600;
  color: var(--text); line-height: 1.15; margin-top: 8px; letter-spacing: -.02em;
}}
.fca-kpi__foot {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 8px; min-height: 20px; }}
.fca-kpi__note {{ font-size: 11.5px; color: var(--dim); }}

/* ── Secciones y cabeceras de gráfico ─────────────────────────────────── */
.fca-section {{ display: flex; align-items: center; gap: 12px; margin: 22px 0 10px; }}
.fca-section__label {{ font-size: 11px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--text); }}
.fca-section__hint {{ font-size: 11.5px; color: var(--dim); }}
.fca-section::after {{ content: ''; flex: 1; height: 1px; background: var(--border); }}
.fca-chart-head {{
  display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 14px;
  border: 1px solid var(--border); border-bottom: 0; border-radius: var(--r) var(--r) 0 0; background: var(--surface);
  font-size: 12px; font-weight: 600; letter-spacing: .04em; color: var(--text);
}}
.fca-chart-head span {{ color: var(--dim); font-family: var(--f-mono); font-size: 11px; font-weight: 500; }}
[data-testid="stVegaLiteChart"] {{ border: 1px solid var(--border); border-radius: var(--r); background: var(--surface-2); padding: 10px 8px 4px; }}
/* Si el gráfico va justo debajo de una cabecera, se pegan como una sola tarjeta. */
[data-testid="stElementContainer"]:has(.fca-chart-head) {{ margin-bottom: -1rem; }}
[data-testid="stElementContainer"]:has(.fca-chart-head) + [data-testid="stElementContainer"] [data-testid="stVegaLiteChart"] {{
  border-top-left-radius: 0; border-top-right-radius: 0;
}}

/* ── Panel lateral / ficha técnica ────────────────────────────────────── */
.fca-panel {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); overflow: hidden; }}
.fca-panel__head {{
  display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 10px 14px;
  border-bottom: 1px solid var(--border); font-size: 11px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--text);
}}
.fca-panel__hero {{ padding: 14px; border-bottom: 1px solid var(--border); background: linear-gradient(180deg, rgba(212,175,55,.06), transparent); }}
.fca-panel__hero span {{ display: block; font-size: 10.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--dim); }}
.fca-panel__hero b {{ display: block; margin-top: 6px; font-family: var(--f-mono); font-variant-numeric: tabular-nums; font-size: 30px; font-weight: 600; color: var(--text); letter-spacing: -.02em; }}
.fca-panel__hero em {{ font-style: normal; display: block; margin-top: 4px; color: var(--muted); font-size: 12.5px; }}
.fca-panel__row {{
  display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 8px 14px;
  border-bottom: 1px solid var(--border); font-size: 12.5px; color: var(--muted); transition: var(--ease);
}}
.fca-panel__row:last-child {{ border-bottom: 0; }}
.fca-panel__row:hover {{ background: rgba(148,163,184,.04); }}
.fca-panel__row b {{ font-family: var(--f-mono); font-variant-numeric: tabular-nums; font-weight: 500; color: var(--text); text-align: right; }}
.fca-panel__foot {{ padding: 10px 14px; display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: var(--muted); background: var(--surface-2); }}

/* Barras de distribución dentro de paneles */
.fca-dist {{ padding: 10px 14px 12px; border-bottom: 1px solid var(--border); }}
.fca-dist__row {{ display: grid; grid-template-columns: minmax(96px, 128px) 1fr 38px; align-items: center; gap: 10px; margin: 6px 0; font-size: 12px; color: var(--muted); }}
.fca-dist__track {{ height: 6px; background: var(--raised); border-radius: 3px; overflow: hidden; }}
.fca-dist__fill {{ height: 100%; border-radius: 3px; }}
.fca-dist__row b {{ font-family: var(--f-mono); font-weight: 500; color: var(--text); text-align: right; }}

/* ── Tarjetas de decisión ─────────────────────────────────────────────── */
.fca-cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 10px; }}
.fca-card {{
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); padding: 14px 16px;
  box-shadow: inset 3px 0 0 var(--accent); transition: var(--ease);
}}
.fca-card:hover {{ border-color: var(--border-strong); background: var(--raised); }}
.fca-card__top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }}
.fca-card__name {{ color: var(--text); font-weight: 600; font-size: 14px; line-height: 1.3; }}
.fca-card__sub {{ color: var(--dim); font-size: 11.5px; margin-top: 3px; font-family: var(--f-mono); }}
.fca-card__grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--border); }}
.fca-card__grid span {{ display: block; color: var(--dim); font-size: 9.5px; text-transform: uppercase; letter-spacing: .08em; }}
.fca-card__grid b {{ font-family: var(--f-mono); font-variant-numeric: tabular-nums; color: var(--text); font-size: 13px; font-weight: 500; }}
.pos {{ color: var(--pos) !important; }} .neg {{ color: var(--neg) !important; }}
/* compatibilidad con versiones anteriores: up = desfavorable, down = favorable */
.up {{ color: var(--neg) !important; }} .down {{ color: var(--pos) !important; }}

/* ── Tiles de navegación ──────────────────────────────────────────────── */
.fca-tile {{
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); padding: 18px 18px 16px;
  height: 100%; transition: var(--ease); position: relative; overflow: hidden;
}}
.fca-tile:hover {{ border-color: var(--gold); background: var(--raised); }}
.fca-tile__kicker {{ font-family: var(--f-mono); font-size: 10.5px; color: var(--gold); letter-spacing: .08em; }}
.fca-tile h3 {{ font-family: var(--f-ui) !important; color: var(--text) !important; font-size: 16px !important; font-weight: 700 !important; margin: 8px 0 6px !important; padding: 0 !important; }}
.fca-tile p {{ color: var(--muted); font-size: 13px; line-height: 1.5; margin: 0; }}
.fca-tile__stat {{ margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border); display: flex; justify-content: space-between; align-items: baseline; font-size: 11px; color: var(--dim); text-transform: uppercase; letter-spacing: .08em; }}
.fca-tile__stat b {{ font-family: var(--f-mono); font-size: 15px; color: var(--text); font-weight: 600; letter-spacing: 0; text-transform: none; }}

/* ── Sidebar ──────────────────────────────────────────────────────────── */
.fca-side-brand {{ padding: 4px 2px 14px; border-bottom: 1px solid var(--border); margin-bottom: 4px; }}
.fca-side-brand b {{ font-size: 15px; letter-spacing: .12em; color: var(--text); }}
.fca-side-brand span {{ display: block; margin-top: 3px; font-size: 11px; color: var(--dim); }}
.fca-side-section {{ display: flex; align-items: center; gap: 8px; margin: 16px 0 4px; font-size: 10.5px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--gold); }}
.fca-side-section::after {{ content: ''; flex: 1; height: 1px; background: var(--border); }}
.fca-side-status {{ display: grid; gap: 6px; padding: 10px 12px; border: 1px solid var(--border); border-radius: var(--r); background: var(--surface-2); margin-top: 6px; }}
.fca-side-status div {{ display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); }}
.fca-side-status b {{ font-family: var(--f-mono); font-weight: 500; color: var(--text); }}

/* ── Estados vacíos, notas y pie ──────────────────────────────────────── */
.fca-empty {{ border: 1px dashed var(--border-strong); border-radius: var(--r); padding: 32px 20px; text-align: center; background: var(--surface-2); }}
.fca-empty b {{ display: block; color: var(--text); font-size: 14px; margin-bottom: 4px; }}
.fca-empty span {{ color: var(--dim); font-size: 12.5px; }}
.fca-note {{ color: var(--dim); font-size: 11.5px; margin-top: 8px; }}
.fca-footer {{
  margin-top: 40px; padding-top: 12px; border-top: 1px solid var(--border);
  display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; color: var(--dim); font-size: 11px;
}}
.fca-footer .num {{ color: var(--muted); }}

@media (max-width: 720px) {{
  .block-container {{ padding: 4rem 1rem 2rem; }}
  .fca-top__divider {{ display: none; }}
  .fca-top__brand {{ flex-wrap: wrap; gap: 10px; }}
  .fca-card__grid {{ grid-template-columns: repeat(2, 1fr); }}
}}
</style>
"""

# ── Formato ──────────────────────────────────────────────────────────────────


def esc(value) -> str:
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return "—"
    return escape(str(value))


def fmt_es(value, decimals: int = 2) -> str:
    """Número con formato argentino: 1.271,45."""
    if value is None or pd.isna(value):
        return "—"
    txt = f"{value:,.{decimals}f}"
    return txt.replace(",", "§").replace(".", ",").replace("§", ".")


def fmt_pct(value) -> str:
    return "—" if value is None or pd.isna(value) else f"{fmt_es(value)}%"


def fmt_pct_s(value, decimals: int = 2) -> str:
    """Porcentaje con signo para rendimientos: +1,46% · −0,71%. Evita mostrar '-0,00%'."""
    if value is None or pd.isna(value):
        return "—"
    value = round(value, decimals) + 0.0
    return f"{'+' if value > 0 else ''}{fmt_es(value, decimals)}%"


def fmt_pp(value) -> str:
    """Variación en puntos porcentuales; evita mostrar '-0,00'."""
    if value is None or pd.isna(value):
        return "—"
    value = round(value, 2) + 0.0
    return f"{'+' if value > 0 else ''}{fmt_es(value)} pp"


def fmt_bp(value) -> str:
    """Puntos básicos con signo: +154 pb."""
    if value is None or pd.isna(value):
        return "—"
    value = round(value) + 0
    return f"{'+' if value > 0 else ''}{fmt_es(value, 0)} pb"


_MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def fmt_fecha_corta(value) -> str:
    """03-dic-26"""
    return f"{value.day:02d}-{_MESES_CORTOS[value.month - 1]}-{value:%y}" if pd.notna(value) else "—"


def fmt_date(value) -> str:
    return value.strftime("%d/%m/%Y") if pd.notna(value) else "—"


def tone_of(value, higher_is_better: bool = False, tol: float = 1e-9) -> str:
    """Tono semántico de una variación. En renta fija, por defecto, subir es desfavorable."""
    if value is None or pd.isna(value) or abs(value) <= tol:
        return "neutral"
    return "pos" if (value > 0) == higher_is_better else "neg"


def badge(text: str, tone: str = "neutral") -> str:
    cls = {"pos": "pos", "neg": "neg", "gold": "gold", "steel": "steel", "live": "live"}.get(tone)
    return f'<span class="fca-badge{f" fca-badge--{cls}" if cls else ""}">{esc(text)}</span>'


# ── Estructura de página ─────────────────────────────────────────────────────


def apply_theme() -> None:
    st.html(_CSS)


def header(title: str, subtitle: str = "", status: str | None = None) -> None:
    meta = badge(status, "live") if status else ""
    st.html(f"""
    <div class="fca-top">
      <div class="fca-top__brand">
        <div class="fca-logo">FCA<small>ASSET MANAGEMENT</small></div>
        <div class="fca-top__divider"></div>
        <div class="fca-top__title"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>
      </div>
      <div class="fca-top__meta">{meta}{badge("Institutional Fixed Income Desk", "gold")}</div>
    </div>""")


def page_setup(title: str, subtitle: str = "", status: str | None = None) -> None:
    """Tema + encabezado; se llama al principio de cada página."""
    apply_theme()
    header(title, subtitle, status)


def ticker_strip(items: list[tuple]) -> None:
    """Franja tipo terminal. items = [(etiqueta, valor, delta?, tono?), ...]"""
    cells = []
    for item in items:
        label, value, delta, tone = (*item, None, None)[:4]
        delta_html = f'<span class="fca-strip__delta {tone or ""}">{esc(delta)}</span>' if delta else ""
        cells.append(
            f'<div class="fca-strip__item"><div class="fca-strip__label">{esc(label)}</div>'
            f'<div class="fca-strip__row"><span class="fca-strip__value">{esc(value)}</span>{delta_html}</div></div>'
        )
    st.html(f'<div class="fca-strip">{"".join(cells)}</div>')


def kpis(items: list[tuple]) -> None:
    """KPI cards. items = [(etiqueta, valor, nota, badge?, tono?, acento?), ...]

    Las tuplas de 3 elementos de la versión anterior siguen funcionando.
    """
    cells = []
    for item in items:
        label, value, note, pill, tone, accent = (*item, None, None, None)[:6]
        accent_css = f' style="--accent:{accent}"' if accent else ""
        pill_html = badge(pill, tone or "neutral") if pill else ""
        cells.append(
            f'<div class="fca-kpi"{accent_css}><div class="fca-kpi__label">{esc(label)}</div>'
            f'<div class="fca-kpi__value">{esc(value)}</div>'
            f'<div class="fca-kpi__foot"><span class="fca-kpi__note">{esc(note) if note else ""}</span>{pill_html}</div></div>'
        )
    st.html(f'<div class="fca-kpis">{"".join(cells)}</div>')


def section(label: str, hint: str = "") -> None:
    hint_html = f'<span class="fca-section__hint">{esc(hint)}</span>' if hint else ""
    st.html(f'<div class="fca-section"><span class="fca-section__label">{esc(label)}</span>{hint_html}</div>')


def chart_head(title: str, meta: str = "") -> None:
    """Cabecera unida al gráfico que se dibuja justo debajo."""
    st.html(f'<div class="fca-chart-head">{esc(title)}<span>{esc(meta)}</span></div>')


def empty_state(title: str, text: str = "") -> None:
    st.html(f'<div class="fca-empty"><b>{esc(title)}</b><span>{esc(text)}</span></div>')


def note(text: str) -> None:
    st.html(f'<div class="fca-note">{esc(text)}</div>')


def footer(note: str = "") -> None:
    st.html(f"""
    <div class="fca-footer">
      <span>© {date.today().year} FCA Asset Management · Uso interno. No constituye recomendación de inversión.</span>
      <span class="num">{esc(note)}</span>
    </div>""")


# ── Paneles ──────────────────────────────────────────────────────────────────


def panel(title: str, rows: list[tuple], hero: tuple | None = None, head_badge: str = "",
          head_tone: str = "neutral", dist: list[tuple] | None = None, foot: str = "") -> None:
    """Panel lateral genérico (ficha técnica, resumen de riesgo).

    rows = [(etiqueta, valor, tono?), ...]
    hero = (etiqueta, valor, detalle?)
    dist = [(etiqueta, cantidad, color), ...]  barras de distribución
    """
    parts = [f'<div class="fca-panel"><div class="fca-panel__head">{esc(title)}'
             f'{badge(head_badge, head_tone) if head_badge else ""}</div>']
    if hero:
        label, value, detail = (*hero, None)[:3]
        parts.append(f'<div class="fca-panel__hero"><span>{esc(label)}</span><b>{esc(value)}</b>'
                     f'{f"<em>{esc(detail)}</em>" if detail else ""}</div>')
    if dist:
        total = sum(n for _, n, _ in dist) or 1
        bars = "".join(
            f'<div class="fca-dist__row"><span>{esc(l)}</span><div class="fca-dist__track">'
            f'<div class="fca-dist__fill" style="width:{100 * n / total:.1f}%;background:{c}"></div></div><b>{n}</b></div>'
            for l, n, c in dist
        )
        parts.append(f'<div class="fca-dist">{bars}</div>')
    for row in rows:
        label, value, tone = (*row, None)[:3]
        parts.append(f'<div class="fca-panel__row"><span>{esc(label)}</span><b class="{tone or ""}">{esc(value)}</b></div>')
    if foot:
        parts.append(f'<div class="fca-panel__foot">{foot}</div>')
    parts.append("</div>")
    st.html("".join(parts))


def summary_panel(res, unidad: str) -> None:
    """Panel 'Resumen' de una serie: último valor, promedio, mínimo, máximo, inicio y variación."""
    if res is None:
        panel("Resumen", [("Sin datos en el período", "")])
        return
    val = (lambda v: f"{fmt_es(v)}%") if unidad == "%" else (lambda v: f"{fmt_es(v, 0)} pb")
    var = res.variacion_pb
    tone = tone_of(var, tol=0.5)
    panel(
        "Resumen",
        rows=[("Promedio", val(res.promedio)), ("Mínimo", val(res.minimo)), ("Máximo", val(res.maximo)),
              (f"Inicio {fmt_fecha_corta(res.fecha_inicio)}", val(res.inicio))],
        hero=(f"Último · {fmt_fecha_corta(res.fecha_ultimo)}", val(res.ultimo)),
        foot=f'<span>Var. en el período</span>{badge(fmt_bp(var), tone)}',
    )


def bond_cards(df: pd.DataFrame) -> None:
    """Tarjetas de decisión en una sola grilla HTML (mucho más liviano que un widget por bono)."""
    cards = []
    for row in df.itertuples(index=False):
        decision = getattr(row, "decision", None)
        decision_txt = decision if isinstance(decision, str) else "Sin decisión"
        tone = {"Buy": "pos", "Hold": "gold"}.get(decision_txt, "neutral")
        accent = SEGMENT_COLORS.get(row.segment, T["border_strong"])
        change = getattr(row, "ytw_change", None)
        change_cls = tone_of(change, tol=0.005) if change is not None else ""
        sub = f"{row.segment} · {esc(row.rating)} · {esc(getattr(row, 'isin', ''))}"
        cards.append(f"""
        <div class="fca-card" style="--accent:{accent}">
          <div class="fca-card__top">
            <div><div class="fca-card__name">{esc(row.issuer)}</div><div class="fca-card__sub">{sub}</div></div>
            {badge(decision_txt, tone)}
          </div>
          <div class="fca-card__grid">
            <div><span>YTW</span><b>{fmt_pct(row.ytw)}</b></div>
            <div><span>Cupón</span><b>{fmt_pct(getattr(row, 'coupon', None))}</b></div>
            <div><span>Vence</span><b>{fmt_date(row.maturity)}</b></div>
            <div><span>Δ YTW 1M</span><b class="{change_cls}">{fmt_pp(change)}</b></div>
          </div>
        </div>""")
    st.html(f'<div class="fca-cards">{"".join(cards)}</div>')


def tile(title: str, text: str, kicker: str = "", stat: tuple[str, str] | None = None) -> None:
    stat_html = f'<div class="fca-tile__stat">{esc(stat[0])}<b>{esc(stat[1])}</b></div>' if stat else ""
    st.html(f'<div class="fca-tile"><div class="fca-tile__kicker">{esc(kicker)}</div>'
            f'<h3>{esc(title)}</h3><p>{esc(text)}</p>{stat_html}</div>')


# ── Sidebar ──────────────────────────────────────────────────────────────────


def sidebar_brand(subtitle: str = "") -> None:
    st.sidebar.html(f'<div class="fca-side-brand"><b>FCA</b><span>{esc(subtitle)}</span></div>')


def sidebar_section(label: str) -> None:
    st.sidebar.html(f'<div class="fca-side-section">{esc(label)}</div>')


def sidebar_status(rows: list[tuple[str, str]]) -> None:
    body = "".join(f"<div><span>{esc(k)}</span><b>{esc(v)}</b></div>" for k, v in rows)
    st.sidebar.html(f'<div class="fca-side-status">{body}</div>')


__all__ = [
    "SEGMENT_LABELS", "DECISION_COLORS", "apply_theme", "badge", "bond_cards", "chart_head", "empty_state", "esc",
    "fmt_bp", "fmt_date", "fmt_es", "fmt_fecha_corta", "fmt_pct", "fmt_pct_s", "fmt_pp", "footer", "header", "kpis", "note",
    "page_setup", "panel", "section", "sidebar_brand", "sidebar_section", "sidebar_status", "summary_panel",
    "ticker_strip", "tile", "tone_of",
]
