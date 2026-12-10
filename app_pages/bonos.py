"""Bonos corporativos: implementación de referencia del sistema de diseño.

Jerarquía de lectura:
  1. Executive strip  — franja de mercado + 5 KPIs críticos.
  2. Analytical core  — curva de rendimiento (65%) + ficha técnica del bono y riesgo del universo (35%).
  3. Granular data    — movimientos, decisiones, grilla de datos y ETFs.
"""
import pandas as pd
import streamlit as st

from fca import charts, ui
from fca.config import BONOS_XLSX, DECISION_COLORS, SEGMENT_COLORS, SEGMENT_LABELS, TOKENS
from fca.data import DataError, load_bonds, load_etfs, trend_curve

try:
    universo = load_bonds()
except DataError as e:
    ui.page_setup("Bonos corporativos", "Curva de rendimiento · Investment Grade y High Yield")
    ui.empty_state("No se pudieron cargar los datos de bonos", str(e))
    st.stop()

df = universo.df
ui.page_setup("Bonos corporativos", "Curva de rendimiento · Investment Grade y High Yield",
              status=f"{len(df)} BONOS · {df['emisor'].nunique()} EMISORES")

# ── Panel de control (sidebar) ───────────────────────────────────────────────
ui.sidebar_brand("Renta fija · Panel de control")
ui.sidebar_section("Universo")
with st.sidebar:
    segmentos_disp = sorted(df["segment"].dropna().unique())
    segmentos = st.pills("Segmento", segmentos_disp, selection_mode="multi", default=segmentos_disp,
                         format_func=lambda s: SEGMENT_LABELS.get(s, s))
    decisiones = None
    if universo.tiene_decision:
        opciones = sorted(df["decision"].fillna("Sin decisión").unique())
        decisiones = st.pills("Decisión", opciones, selection_mode="multi", default=opciones)

ui.sidebar_section("Emisor y plazo")
with st.sidebar:
    emisores = st.multiselect("Emisores", sorted(df["emisor"].unique()), placeholder="Todos los emisores")
    anio_min, anio_max = int(df["maturity"].dt.year.min()), int(df["maturity"].dt.year.max())
    anios = (st.slider("Año de vencimiento", anio_min, anio_max, (anio_min, anio_max))
             if anio_min < anio_max else (anio_min, anio_max))

mask = df["segment"].isin(segmentos or []) & df["maturity"].dt.year.between(*anios)
if emisores:
    mask &= df["emisor"].isin(emisores)
if decisiones is not None:
    mask &= df["decision"].fillna("Sin decisión").isin(decisiones)
sel = df[mask]

ui.sidebar_section("Estado")
ui.sidebar_status([
    ("Bonos visibles", f"{len(sel)} / {len(df)}"),
    ("Emisores", f"{sel['emisor'].nunique()}"),
    ("Archivo", BONOS_XLSX.name),
    ("Avisos de datos", f"{len(universo.avisos)}"),
])
if universo.avisos:
    with st.sidebar.expander("Ver avisos de calidad de datos", icon=":material/info:"):
        for aviso in universo.avisos:
            st.caption(aviso)

if sel.empty:
    ui.empty_state("No hay bonos que cumplan los filtros", "Ajustá segmento, decisión, emisor o plazo en el panel lateral.")
    st.stop()

# ── 1 · Executive strip ──────────────────────────────────────────────────────
ig, hy = sel[sel["segment"] == "IG"], sel[sel["segment"] == "HY"]
spread = (hy["ytw"].mean() - ig["ytw"].mean()) * 100 if len(ig) and len(hy) else None
spread_prev = None
if spread is not None and "ytw_prev" in sel:
    spread_prev = (hy["ytw_prev"].mean() - ig["ytw_prev"].mean()) * 100
d_ytw = sel["ytw_change"].mean() if "ytw_change" in sel else None
d_spread = spread - spread_prev if spread is not None and spread_prev is not None else None
bajo_par = int((sel["price"] < 100).sum()) if "price" in sel else None

ui.ticker_strip([
    ("IG · YTW", ui.fmt_pct(ig["ytw"].mean()), ui.fmt_pp(ig["ytw_change"].mean()) if "ytw_change" in ig else None,
     ui.tone_of(ig["ytw_change"].mean() if "ytw_change" in ig else None, tol=0.005)),
    ("HY · YTW", ui.fmt_pct(hy["ytw"].mean()), ui.fmt_pp(hy["ytw_change"].mean()) if "ytw_change" in hy else None,
     ui.tone_of(hy["ytw_change"].mean() if "ytw_change" in hy else None, tol=0.005)),
    ("Spread HY − IG", ui.fmt_bp(spread).lstrip("+") if spread is not None else "—", ui.fmt_bp(d_spread) if d_spread is not None else None,
     ui.tone_of(d_spread, tol=0.5)),
    ("Precio medio", ui.fmt_es(sel["price"].mean()) if "price" in sel else "—", f"{bajo_par} bajo la par" if bajo_par is not None else None),
    ("G-spread mediano", ui.fmt_bp(sel["gspread"].median()).lstrip("+") if "gspread" in sel else "—"),
    ("Vencimiento medio", f"{ui.fmt_es(((sel['maturity'] - pd.Timestamp.today()).dt.days / 365.25).mean(), 1)} años"),
])

decision_counts = sel["decision"].fillna("Sin decisión").value_counts() if universo.tiene_decision else pd.Series(dtype=int)
ui.kpis([
    ("Bonos en análisis", f"{len(sel)}", f"{sel['emisor'].nunique()} emisores", f"de {len(df)}", "neutral", TOKENS["gold"]),
    ("YTW promedio", ui.fmt_pct(sel["ytw"].mean()), "Yield to worst",
     f"{ui.fmt_pp(d_ytw)} 1M" if d_ytw is not None else None, ui.tone_of(d_ytw, tol=0.005), TOKENS["steel"]),
    ("Spread HY − IG", ui.fmt_bp(spread).lstrip("+") if spread is not None else "—", "Diferencia de YTW promedio",
     f"{ui.fmt_bp(d_spread)} 1M" if d_spread is not None else None, ui.tone_of(d_spread, tol=0.5), TOKENS["gold"]),
    ("Cupón promedio", ui.fmt_pct(sel["coupon"].mean()) if "coupon" in sel else "—", "Sobre bonos con cupón informado",
     None, None, TOKENS["border_strong"]),
    ("Señal del comité", f"{int(decision_counts.get('Buy', 0))} Buy", f"{int(decision_counts.get('Hold', 0))} en Hold",
     "Activo" if universo.tiene_decision else None, "pos", TOKENS["pos"]),
])

# ── 2 · Analytical core ──────────────────────────────────────────────────────
ui.section("Curva de rendimiento", "Clic en la leyenda aísla un segmento · Shift + rueda para zoom · doble clic restablece")
core, side = st.columns([0.65, 0.35], gap="medium")

opciones_bono = sel.sort_values(["emisor", "maturity"]).index.tolist()
with side:
    elegido = st.selectbox(
        "Ficha técnica", opciones_bono, index=opciones_bono.index(sel["ytw"].idxmax()),
        format_func=lambda i: f"{sel.at[i, 'emisor']} · {sel.at[i, 'maturity']:%m/%Y} · {ui.fmt_pct(sel.at[i, 'ytw'])}",
    )
    b = sel.loc[elegido]
    anios_al_vto = (b["maturity"] - pd.Timestamp.today()).days / 365.25
    cambio = b.get("ytw_change")
    decision_b = b.get("decision") if isinstance(b.get("decision"), str) else "Sin decisión"
    filas = [
        ("ISIN", b.get("isin")),
        ("Segmento", f"{b['segment']} · {SEGMENT_LABELS.get(b['segment'], '')}"),
        ("Rating", b.get("rating")),
        ("Industria", b.get("industry")),
        ("Cupón", ui.fmt_pct(b.get("coupon"))),
        ("Vencimiento", f"{ui.fmt_date(b['maturity'])} · {ui.fmt_es(anios_al_vto, 1)}a"),
        ("Precio", ui.fmt_es(b.get("price"))),
        ("YTW mes anterior", ui.fmt_pct(b.get("ytw_prev"))),
        ("Δ YTW 1M", ui.fmt_pp(cambio), ui.tone_of(cambio, tol=0.005)),
        ("G-spread", ui.fmt_bp(b.get("gspread")).lstrip("+")),
        ("Mínimo", f"US$ {ui.fmt_es(b.get('min_settlement'), 0)}"),
        ("Outstanding", f"US$ {ui.fmt_es(b.get('outstanding') / 1e6, 0)} M" if pd.notna(b.get("outstanding")) else "—"),
    ]
    ui.panel(
        "Ficha técnica", filas,
        hero=(b.get("issuer"), ui.fmt_pct(b["ytw"]), "Yield to worst"),
        head_badge=decision_b, head_tone={"Buy": "pos", "Hold": "gold"}.get(decision_b, "neutral"),
    )

with core:
    ui.chart_head("YTW vs. vencimiento · tendencia cuadrática por segmento", f"{len(sel)} BONOS")
    st.altair_chart(charts.yield_curve(sel, trend_curve(sel), height=560, highlight=elegido), theme=None, width="stretch")

ui.section("Riesgo del universo")
r1, r2, r3 = st.columns(3, gap="medium")
with r1:
    ui.panel("Composición por segmento", [], dist=[
        (SEGMENT_LABELS.get(s, s), int((sel["segment"] == s).sum()), SEGMENT_COLORS.get(s, TOKENS["text_dim"]))
        for s in segmentos_disp])
with r2:
    ui.panel("Señal del comité", [], dist=[
        (k, int(v), DECISION_COLORS.get(k, TOKENS["text_dim"])) for k, v in decision_counts.items()]
        if universo.tiene_decision else [("Sin columna de decisión", 0, TOKENS["text_dim"])])
with r3:
    plazos = pd.cut((sel["maturity"] - pd.Timestamp.today()).dt.days / 365.25, [-1, 2, 4, 6, 100],
                    labels=["< 2 años", "2 – 4 años", "4 – 6 años", "> 6 años"])
    ui.panel("Perfil de vencimientos", [], dist=[
        (str(k), int(v), TOKENS["steel"]) for k, v in plazos.value_counts(sort=False).items()])

# ── 3 · Granular data ────────────────────────────────────────────────────────
ui.section("Detalle")
tab_mov, tab_decision, tab_tabla, tab_etf = st.tabs(["Movimientos 1M", "Decisiones", "Datos", "ETFs"])

with tab_mov:
    if "ytw_change" in sel and sel["ytw_change"].notna().any():
        ui.chart_head("Mayores variaciones de YTW contra el mes anterior", "ROJO: SUBE YTW · VERDE: BAJA YTW")
        st.altair_chart(charts.ytw_movers(sel), theme=None, width="stretch")
    else:
        ui.empty_state("Sin datos del mes anterior", "Agregá la columna 'Prev month YTW%' al Excel para ver los movimientos.")

with tab_decision:
    if not universo.tiene_decision:
        ui.empty_state("Sección inactiva", "Agregá una columna 'Decisión' (Buy / Hold / Done) al Excel para activarla.")
    else:
        orden = st.segmented_control("Ordenar por", ["Vencimiento", "YTW", "Emisor"], default="Vencimiento")
        clave = {"Vencimiento": ("maturity", True), "YTW": ("ytw", False), "Emisor": ("issuer", True)}[orden or "Vencimiento"]
        ui.bond_cards(sel.sort_values(clave[0], ascending=clave[1]))

with tab_tabla:
    columnas = {
        "issuer": "Emisor", "isin": "ISIN", "segment": "IG/HY", "rating": "Rating", "coupon": "Cupón %",
        "maturity": "Vencimiento", "price": "Precio", "ytw": "YTW %", "ytw_change": "Δ YTW (pp)",
        "gspread": "G-spread (pb)", "industry": "Industria", "min_settlement": "Mínimo",
        "outstanding": "Outstanding US$", "decision": "Decisión",
    }
    tabla = sel[[c for c in columnas if c in sel]].rename(columns=columnas)
    precio_max = float(max(110, (sel["price"].max() if "price" in sel else 110) or 110))
    st.dataframe(
        tabla, hide_index=True, height=560, row_height=34,
        column_config={
            "Emisor": st.column_config.TextColumn(pinned=True, width="medium"),
            "Vencimiento": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Cupón %": st.column_config.NumberColumn(format="%.3f"),
            "Precio": st.column_config.ProgressColumn("Precio (paridad)", format="%.2f", min_value=0, max_value=precio_max,
                                                      help="Precio limpio sobre 100 de valor nominal"),
            "YTW %": st.column_config.ProgressColumn(format="%.2f%%", min_value=0, max_value=float(sel["ytw"].max())),
            "Δ YTW (pp)": st.column_config.NumberColumn(format="%+.2f"),
            "G-spread (pb)": st.column_config.NumberColumn(format="%.0f"),
            "Mínimo": st.column_config.NumberColumn(format="$%,.0f"),
            "Outstanding US$": st.column_config.NumberColumn(format="compact"),
        },
    )
    st.download_button("Descargar selección (CSV)", tabla.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"bonos_fca_{pd.Timestamp.today():%Y%m%d}.csv", mime="text/csv",
                       icon=":material/download:")

with tab_etf:
    try:
        etfs = load_etfs()
    except DataError as e:
        ui.empty_state("No se pudieron cargar los ETFs", str(e))
    else:
        e1, e2 = st.columns([0.6, 0.4], gap="medium")
        with e1:
            if {"vto", "ytw"} <= set(etfs.columns) and etfs["vto"].notna().any():
                ui.chart_head("ETFs de vencimiento fijo · YTW por año", f"{int(etfs['vto'].notna().sum())} ETFS")
                st.altair_chart(charts.etf_curve(etfs, height=380), theme=None, width="stretch")
        with e2:
            st.dataframe(
                etfs.rename(columns={"ticker": "Ticker", "tipo": "Tipo", "segment": "IG/HY", "vto": "Vto",
                                     "ter": "TER %", "ytw": "YTW %", "link": "Ficha"}),
                hide_index=True, height=440, row_height=34,
                column_config={
                    "Ticker": st.column_config.TextColumn(pinned=True),
                    "Vto": st.column_config.NumberColumn(format="%d"),
                    "TER %": st.column_config.NumberColumn(format="%.2f%%"),
                    "YTW %": st.column_config.ProgressColumn(format="%.2f%%", min_value=0,
                                                             max_value=float(etfs["ytw"].max() if "ytw" in etfs else 10)),
                    "Ficha": st.column_config.LinkColumn(display_text="Ver ficha"),
                },
            )

ui.footer(f"{len(df)} bonos válidos de {universo.total_archivo} filas · Fuente: {BONOS_XLSX.name}")
