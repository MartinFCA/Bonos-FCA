"""Inicio: tablero de entrada con el pulso del universo y accesos a cada sección."""
import pandas as pd
import streamlit as st

from fca import charts, ui
from fca.config import TOKENS
from fca.data import DataError, list_emisiones, list_reports, load_bonds, resumen, trend_curve

ui.page_setup("Plataforma de inversiones", "Renta fija corporativa · Estrategia del comité")

try:
    universo = load_bonds()
    df = universo.df
except DataError as e:
    universo, df = None, None
    ui.empty_state("Datos de bonos no disponibles", str(e))

emisiones, _ = list_emisiones()
reportes = list_reports()

# ── 1 · Executive strip ──────────────────────────────────────────────────────
if df is not None:
    ig, hy = df[df["segment"] == "IG"], df[df["segment"] == "HY"]
    spread = (hy["ytw"].mean() - ig["ytw"].mean()) * 100 if len(ig) and len(hy) else None
    d_ytw = df["ytw_change"].mean() if "ytw_change" in df else None

    strip = [
        ("IG · YTW", ui.fmt_pct(ig["ytw"].mean()), f"{len(ig)} bonos"),
        ("HY · YTW", ui.fmt_pct(hy["ytw"].mean()), f"{len(hy)} bonos"),
        ("Spread HY − IG", ui.fmt_bp(spread).lstrip("+") if spread is not None else "—"),
    ]
    for e in emisiones[:3]:
        r = resumen(e.serie[e.serie["fecha"] >= e.serie["fecha"].max() - pd.DateOffset(months=1)], "ytm")
        if r:
            strip.append((f"{e.emisor} · YTM", f"{ui.fmt_es(r.ultimo)}%", f"{ui.fmt_bp(r.variacion_pb)} 1M",
                          ui.tone_of(r.variacion_pb, tol=0.5)))
    ui.ticker_strip(strip)

    ui.kpis([
        ("Bonos en seguimiento", f"{len(df)}", f"{df['emisor'].nunique()} emisores", None, None, TOKENS["gold"]),
        ("YTW promedio", ui.fmt_pct(df["ytw"].mean()), "Universo completo",
         f"{ui.fmt_pp(d_ytw)} 1M" if d_ytw is not None else None, ui.tone_of(d_ytw, tol=0.005), TOKENS["steel"]),
        ("Investment Grade", f"{len(ig)}", f"YTW {ui.fmt_pct(ig['ytw'].mean())}", "IG", "steel", TOKENS["steel"]),
        ("High Yield", f"{len(hy)}", f"YTW {ui.fmt_pct(hy['ytw'].mean())}", "HY", "gold", TOKENS["gold"]),
        ("Emisiones analizadas", f"{len(emisiones)}", "Series históricas Cbonds", None, None, TOKENS["border_strong"]),
    ])

    # ── 2 · Analytical core ──────────────────────────────────────────────────
    ui.section("Pulso de mercado")
    core, side = st.columns([0.65, 0.35], gap="medium")
    with core:
        ui.chart_head("Curva de rendimiento del universo", f"{len(df)} BONOS")
        st.altair_chart(charts.yield_curve(df, trend_curve(df), height=400, n_labels=3), theme=None, width="stretch")
    with side:
        filas = []
        for e in emisiones:
            r = resumen(e.serie[e.serie["fecha"] >= e.serie["fecha"].max() - pd.DateOffset(months=1)], "ytm")
            if r:
                filas.append((f"{e.emisor} {e.cupon:g}% {e.vencimiento:%Y}" if e.cupon and e.vencimiento is not None else e.emisor,
                              f"{ui.fmt_es(r.ultimo)}%  {ui.fmt_bp(r.variacion_pb)}", ui.tone_of(r.variacion_pb, tol=0.5)))
        ui.panel("Emisiones en seguimiento · YTM y Δ 1M", filas or [("Sin emisiones cargadas", "")],
                 head_badge=f"{len(emisiones)} BONOS", head_tone="steel")
        st.page_link("app_pages/emisiones.py", label="Abrir análisis de emisiones", icon=":material/arrow_forward:")

# ── 3 · Accesos ──────────────────────────────────────────────────────────────
ui.section("Secciones")
c1, c2, c3, c4 = st.columns(4, gap="medium")
with c1:
    ui.tile("Bonos corporativos", "Curva IG/HY, ficha técnica por bono, decisiones del comité, grilla de datos y ETFs.",
            kicker="01 · RENTA FIJA", stat=("Universo", f"{len(df)} bonos" if df is not None else "—"))
    st.page_link("app_pages/bonos.py", label="Abrir dashboard", icon=":material/arrow_forward:")
with c2:
    ui.tile("Análisis de emisiones", "Evolución histórica de YTM y G-spread de cada emisión, con resumen y comparación.",
            kicker="02 · EMISIONES", stat=("Series", f"{len(emisiones)}"))
    st.page_link("app_pages/emisiones.py", label="Ver análisis", icon=":material/arrow_forward:")
with c3:
    ui.tile("Market Views y carteras", "Visión de mercado y carteras modelo del comité de inversiones.",
            kicker="03 · ESTRATEGIA", stat=("Último reporte", reportes[0].label if reportes else "—"))
    st.page_link("app_pages/estrategia.py", label="Ver reporte", icon=":material/arrow_forward:")
with c4:
    ui.tile("Recursos", "Historial de reportes Market Views y descargas para uso interno.",
            kicker="04 · RECURSOS", stat=("Reportes", f"{len(reportes)}"))
    st.page_link("app_pages/recursos.py", label="Ir a recursos", icon=":material/arrow_forward:")

ui.footer("Uso interno del comité")
