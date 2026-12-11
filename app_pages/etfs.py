"""ETFs UCITS de renta fija: performance, riesgo y retornos mensuales.

Jerarquía de lectura:
  1. Executive strip  — rendimiento por familia + 6 KPIs de la selección.
  2. Analytical core  — 4 pestañas: base 100, riesgo vs. retorno, mapa de calor, ficha individual.
  3. Granular data    — grilla de métricas o precios mensuales, con descarga CSV.

En ETFs, a diferencia de los rendimientos de bonos (YTW), subir es favorable: verde = mejor retorno.
"""
import pandas as pd
import streamlit as st

from fca import charts, ui
from fca.config import ETF_FAMILIAS, ETF_FAMILY_COLORS, ETFS_FI_XLSX, TOKENS
from fca.data import DataError, load_etfs_fixed_income
from fca.data.etfs_fixed_income import BLOQUE_TODOS

TITULO = "ETFs de renta fija"
SUBTITULO = "UCITS iShares · iBonds IG Corp, iBonds HY y High Yield amplio"
_MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

try:
    u = load_etfs_fixed_income()
except DataError as e:
    ui.page_setup(TITULO, SUBTITULO)
    ui.empty_state("No se pudieron cargar los ETFs de renta fija", str(e))
    st.stop()

res = u.resumen
ui.page_setup(TITULO, SUBTITULO, status=f"{len(res)} ETFS · DATOS AL {ui.fmt_date(u.ultimo_dato)}")


def mes_anio(fecha) -> str:
    return f"{_MESES[fecha.month - 1]}-{fecha.year}" if fecha is not None and pd.notna(fecha) else "—"


def corto(nombre) -> str:
    """'iShares iBonds Dec 2028 Term $ Corp UCITS (Acc)' → 'iBonds Dec 2028 Term $ Corp'"""
    if not isinstance(nombre, str):
        return ""
    return nombre.replace("iShares ", "").replace(" UCITS", "").replace(" (Acc)", "").strip()


def tono(v) -> str:
    return ui.tone_of(v, higher_is_better=True, tol=0.005)


def acento(v) -> str:
    return TOKENS["pos"] if pd.notna(v) and v > 0 else TOKENS["neg"] if pd.notna(v) and v < 0 else TOKENS["border_strong"]


colores = charts.etf_ticker_colors(res)
familias_disp = [f for f in ETF_FAMILIAS if f in set(res["familia"])] + \
    sorted(set(res["familia"].dropna()) - set(ETF_FAMILIAS))

# ── Panel lateral: estado del archivo ────────────────────────────────────────
ui.sidebar_brand("Renta fija · ETFs UCITS")
ui.sidebar_section("Estado")
ui.sidebar_status([
    ("ETFs en archivo", f"{len(res)}"),
    ("Último dato", ui.fmt_date(u.ultimo_dato)),
    ("Base YTD", ui.fmt_date(u.base_ytd)),
    ("Base 12m", ui.fmt_date(u.base_12m)),
    ("Archivo", ETFS_FI_XLSX.name),
    ("Avisos de datos", f"{len(u.avisos)}"),
])
if u.avisos:
    with st.sidebar.expander("Ver avisos de calidad de datos", icon=":material/info:"):
        for aviso in u.avisos:
            st.caption(aviso)

# ── Filtros superiores ───────────────────────────────────────────────────────
f1, f2 = st.columns([0.42, 0.58], gap="medium")
with f1:
    familia = st.segmented_control("Familia", ["Todos", *familias_disp], default="Todos") or "Todos"
universo_fam = res if familia == "Todos" else res[res["familia"] == familia]
nombres = dict(zip(res["ticker"], res["nombre"].map(corto) if "nombre" in res else res["ticker"]))
with f2:
    elegidos = st.multiselect("Tickers", universo_fam["ticker"].tolist(), placeholder="Todos los ETFs de la familia",
                              format_func=lambda t: f"{t} · {nombres.get(t, '')}", key=f"tickers_{familia}")
sel = universo_fam[universo_fam["ticker"].isin(elegidos)] if elegidos else universo_fam
tickers_sel = sel["ticker"].tolist()

if sel.empty:
    ui.empty_state("No hay ETFs que cumplan los filtros", "Elegí otra familia o quitá tickers de la selección.")
    st.stop()

# ── 1 · Executive strip ──────────────────────────────────────────────────────
strip = []
for fam in familias_disp:
    g = res[res["familia"] == fam]
    ytd, doce = g["rend_ytd"].mean(), g["rend_12m"].mean()
    strip.append((f"{fam} · YTD", ui.fmt_pct_s(ytd), f"12m {ui.fmt_pct_s(doce)}" if pd.notna(doce) else "12m n.d.", tono(doce)))
strip += [
    ("Último dato", ui.fmt_date(u.ultimo_dato)),
    ("Base YTD", ui.fmt_date(u.base_ytd)),
    ("Base 12m", ui.fmt_date(u.base_12m)),
]
ui.ticker_strip(strip)

con_ytd = sel.dropna(subset=["rend_ytd"])
mejor = con_ytd.loc[con_ytd["rend_ytd"].idxmax()] if not con_ytd.empty else None
peor = con_ytd.loc[con_ytd["rend_ytd"].idxmin()] if not con_ytd.empty else None
ytd_prom, doce_prom, vol_prom = sel["rend_ytd"].mean(), sel["rend_12m"].mean(), sel["volatilidad"].mean()
n_12m = int(sel["rend_12m"].notna().sum())
ui.kpis([
    ("ETFs seleccionados", f"{len(sel)}", f"{sel['familia'].nunique()} familia(s)", f"de {len(res)}", "neutral", TOKENS["gold"]),
    ("Retorno YTD promedio", ui.fmt_pct_s(ytd_prom), f"Desde {ui.fmt_date(u.base_ytd)}", None, None, acento(ytd_prom)),
    ("Retorno 12m promedio", ui.fmt_pct_s(doce_prom), f"{n_12m} de {len(sel)} con 12 meses de historia", None, None,
     acento(doce_prom)),
    ("Volatilidad promedio", ui.fmt_pct(vol_prom), "Anualizada · retornos mensuales", None, None, TOKENS["steel"]),
    ("Mejor YTD", mejor["ticker"] if mejor is not None else "—", nombres.get(mejor["ticker"], "") if mejor is not None else "",
     ui.fmt_pct_s(mejor["rend_ytd"]) if mejor is not None else None, "pos", TOKENS["pos"]),
    ("Peor YTD", peor["ticker"] if peor is not None else "—", nombres.get(peor["ticker"], "") if peor is not None else "",
     ui.fmt_pct_s(peor["rend_ytd"]) if peor is not None else None, tono(peor["rend_ytd"]) if peor is not None else None,
     TOKENS["neg"]),
])

# ── 2 · Analytical core ──────────────────────────────────────────────────────
ui.section("Análisis", "Clic en la leyenda aísla una serie · pasá el mouse para ver el detalle de cada mes")
tab_base, tab_riesgo, tab_mapa, tab_ficha = st.tabs(
    ["Comparativa base 100", "Riesgo vs. retorno y vencimientos", "Retornos mensuales", "Evolución individual"])

with tab_base:
    todos = u.bloque(BLOQUE_TODOS)
    opciones_modo = ["Por familia homogénea"] + ([f"Todos desde {mes_anio(todos.fecha_base)}"] if todos else [])
    c_modo, c_fam = st.columns([0.42, 0.58], gap="medium")
    with c_modo:
        modo = st.segmented_control("Rebase", opciones_modo, default=opciones_modo[0]) or opciones_modo[0]
    if modo.startswith("Todos"):
        bloque = todos
    else:
        fams_sel = [f for f in familias_disp if f in set(sel["familia"]) and u.bloque(f)]
        fam_bloque = fams_sel[0] if fams_sel else None
        if len(fams_sel) > 1:
            with c_fam:
                fam_bloque = st.segmented_control("Bloque", fams_sel, default=fams_sel[0]) or fams_sel[0]
        bloque = u.bloque(fam_bloque) if fam_bloque else None

    serie = bloque.serie[bloque.serie["ticker"].isin(tickers_sel)] if bloque else pd.DataFrame()
    if serie.empty:
        ui.empty_state("Sin serie base 100 para la selección", "La hoja 'Base 100' no tiene un bloque con estos ETFs.")
    else:
        b_core, b_side = st.columns([0.68, 0.32], gap="medium")
        with b_core:
            nombre_bloque = "Todos los ETFs" if bloque.nombre == BLOQUE_TODOS else bloque.nombre
            ui.chart_head(f"{nombre_bloque} · base 100",
                          f"BASE = {ui.fmt_date(bloque.fecha_base)} · {serie['ticker'].nunique()} ETFS")
            st.altair_chart(charts.etf_base100(serie, colores, height=470), theme=None, width="stretch")
        with b_side:
            fin = serie.sort_values("fecha").groupby("ticker")["valor"].last().sub(100).sort_values(ascending=False)
            top = fin.index[0]
            ui.panel(
                "Ranking desde la base",
                [(f"{i:02d}  {t}", ui.fmt_pct_s(v), tono(v)) for i, (t, v) in enumerate(fin.items(), start=1)],
                hero=(f"Mejor · {top} · {nombres.get(top, '')}", ui.fmt_pct_s(fin.iloc[0]),
                      f"{mes_anio(bloque.fecha_base)} → {mes_anio(serie['fecha'].max())}"),
                foot=f'<span>Dispersión mejor − peor</span>'
                     f'{ui.badge(ui.fmt_es(fin.iloc[0] - fin.iloc[-1]) + " pp", "steel")}',
            )

with tab_riesgo:
    metricas = {"Rend. 12m": "rend_12m", "Rend. YTD 2026": "rend_ytd", "Rend. desde inicio": "rend_inicio"}
    etiqueta = st.segmented_control("Rendimiento (eje Y)", list(metricas), default="Rend. 12m") or "Rend. 12m"
    campo = metricas[etiqueta]
    r_core, r_side = st.columns([0.6, 0.4], gap="medium")
    with r_core:
        validos = sel.dropna(subset=["volatilidad", campo])
        ui.chart_head(f"Volatilidad anualizada vs. {etiqueta}", f"{len(validos)} ETFS · PUNTEADO: PROMEDIO")
        if validos.empty:
            ui.empty_state("Sin datos para este rendimiento", "Ningún ETF de la selección tiene ese dato.")
        else:
            st.altair_chart(charts.etf_risk_return(sel, campo, etiqueta, height=460), theme=None, width="stretch")
    with r_side:
        ibonds = sel.dropna(subset=["vencimiento", campo]) if "vencimiento" in sel else pd.DataFrame()
        ui.chart_head(f"Escalera iBonds · {etiqueta} por vencimiento", f"{len(ibonds)} ETFS")
        if ibonds.empty:
            ui.empty_state("Sin ETFs de vencimiento fijo", "La escalera solo incluye iBonds (con año de vencimiento).")
        else:
            st.altair_chart(charts.etf_ladder(sel, campo, etiqueta, height=460), theme=None, width="stretch")
    faltan = sel.loc[sel[campo].isna(), "ticker"].tolist()
    if faltan:
        ui.note(f"Sin dato de {etiqueta} (historia insuficiente): {', '.join(faltan)}. No aparecen en estos gráficos.")

with tab_mapa:
    periodo = st.segmented_control("Período", ["12 meses", "YTD", "Toda la serie"], default="12 meses") or "12 meses"
    ret = u.retornos[u.retornos["ticker"].isin(tickers_sel)]
    if periodo == "12 meses" and u.ultimo_dato is not None:
        ret = ret[ret["fecha"] > u.ultimo_dato - pd.DateOffset(months=12)]
    elif periodo == "YTD" and u.base_ytd is not None:
        ret = ret[ret["fecha"] > u.base_ytd]
    if ret.empty:
        ui.empty_state("Sin retornos mensuales", "La hoja 'Retornos mensuales' no tiene datos para la selección.")
    else:
        ui.chart_head("Retorno mensual por ETF", f"{ret['fecha'].nunique()} MESES · VARIACIÓN DEL CIERRE VS. MES ANTERIOR")
        st.altair_chart(charts.etf_heatmap(ret, tickers_sel), theme=None, width="stretch")
        positivos = ret.assign(pos=ret["retorno"] > 0).groupby("ticker")["pos"].mean().reindex(tickers_sel).dropna()
        ui.note("Escala de color recortada al percentil 95, para que un mes extremo no apague al resto. "
                f"Meses positivos: {' · '.join(f'{t} {v:.0%}' for t, v in positivos.items())}.")

with tab_ficha:
    elegido = st.selectbox("ETF", tickers_sel, format_func=lambda t: f"{t} · {nombres.get(t, '')}")
    e = sel.set_index("ticker").loc[elegido]
    precios = u.precios[u.precios["ticker"] == elegido]
    i_core, i_side = st.columns([0.65, 0.35], gap="medium")
    with i_core:
        ui.chart_head(f"{elegido} · precio de cierre mensual (USD)",
                      "BANDA: RANGO MÁX–MÍN DEL MES" if "maximo" in precios and precios["maximo"].notna().any() else "")
        if precios.empty:
            ui.empty_state("Sin serie de precios", f"No hay precios de {elegido} en las hojas 'Precios' ni 'Datos completos'.")
        else:
            st.altair_chart(charts.etf_price(precios, height=470), theme=None, width="stretch")
    with i_side:
        filas = [("Ticker", elegido), ("Familia", e["familia"])]
        if pd.notna(e.get("vencimiento")):
            filas.append(("Vencimiento", f"dic-{int(e['vencimiento'])}"))
        filas += [
            ("Inicio serie", ui.fmt_date(e.get("inicio"))),
            ("Precio inicio", f"US$ {ui.fmt_es(e.get('precio_inicio'))}"),
            ("Rend. desde inicio", ui.fmt_pct_s(e.get("rend_inicio")), tono(e.get("rend_inicio"))),
            ("Rend. YTD", ui.fmt_pct_s(e.get("rend_ytd")), tono(e.get("rend_ytd"))),
            ("Rend. 12m", ui.fmt_pct_s(e.get("rend_12m")) if pd.notna(e.get("rend_12m")) else "n.d.", tono(e.get("rend_12m"))),
            ("Volatilidad anualizada", ui.fmt_pct(e.get("volatilidad"))),
            ("Mejor mes", ui.fmt_pct_s(e.get("mejor_mes")), "pos"),
            ("Peor mes", ui.fmt_pct_s(e.get("peor_mes")), "neg"),
        ]
        if not precios.empty:
            p_max, p_min = precios.loc[precios["cierre"].idxmax()], precios.loc[precios["cierre"].idxmin()]
            filas += [("Máximo del período", f"{ui.fmt_es(p_max['cierre'])} · {mes_anio(p_max['fecha'])}"),
                      ("Mínimo del período", f"{ui.fmt_es(p_min['cierre'])} · {mes_anio(p_min['fecha'])}")]
            if "volumen" in precios and precios["volumen"].notna().any():
                filas.append(("Volumen mensual prom.", ui.fmt_es(precios["volumen"].mean(), 0)))
        fam_tono = {"iBonds IG Corp": "steel", "iBonds HY": "gold"}.get(e["familia"], "neutral")
        ui.panel("Ficha del ETF", filas,
                 hero=(nombres.get(elegido, elegido), f"US$ {ui.fmt_es(e.get('precio_ultimo'))}",
                       f"Último precio · {ui.fmt_date(e.get('ultimo_dato'))}"),
                 head_badge=e["familia"], head_tone=fam_tono)

# ── 3 · Granular data ────────────────────────────────────────────────────────
ui.section("Datos")
vista = st.segmented_control("Vista", ["Métricas por ETF", "Precios mensuales"], default="Métricas por ETF") \
    or "Métricas por ETF"
hoy = pd.Timestamp.today()

if vista == "Métricas por ETF":
    columnas = {
        "ticker": "Ticker", "nombre": "Nombre", "familia": "Familia", "vencimiento": "Vto.", "inicio": "Inicio serie",
        "precio_inicio": "Precio inicio", "precio_ultimo": "Último precio", "rend_inicio": "Desde inicio %",
        "rend_ytd": "YTD %", "rend_12m": "12m %", "volatilidad": "Volatilidad %", "mejor_mes": "Mejor mes %",
        "peor_mes": "Peor mes %",
    }
    tabla = sel[[c for c in columnas if c in sel]].rename(columns=columnas).reset_index(drop=True)
    if "Vto." in tabla:
        # Texto: los HY amplio no tienen vencimiento y la grilla mostraría "None".
        tabla["Vto."] = tabla["Vto."].map(lambda v: "—" if pd.isna(v) else str(int(v)))
    rend_cols = [c for c in ("Desde inicio %", "YTD %", "12m %", "Mejor mes %", "Peor mes %") if c in tabla]

    def color_ret(v):
        if pd.isna(v) or abs(v) < 0.005:
            return f"color: {TOKENS['text_muted']}"
        return f"color: {TOKENS['pos'] if v > 0 else TOKENS['neg']}"

    estilo = tabla.style.map(color_ret, subset=rend_cols)
    st.dataframe(
        estilo, hide_index=True, row_height=34, height=min(36 + 34 * len(tabla), 560),
        column_config={
            "Ticker": st.column_config.TextColumn(pinned=True, width="small"),
            "Nombre": st.column_config.TextColumn(width="large"),
            "Vto.": st.column_config.TextColumn(width="small"),
            "Inicio serie": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Precio inicio": st.column_config.NumberColumn(format="%.2f"),
            "Último precio": st.column_config.NumberColumn(format="%.2f"),
            **{c: st.column_config.NumberColumn(format="%+.2f%%") for c in rend_cols},
            "Volatilidad %": st.column_config.ProgressColumn(
                format="%.2f%%", min_value=0.0, max_value=float(max(sel["volatilidad"].max(), 1.0)),
                help="Desvío estándar de los retornos mensuales, anualizado"),
        },
    )
    descarga, nombre_archivo = tabla, f"etfs_renta_fija_metricas_{hoy:%Y%m%d}.csv"
else:
    precios = u.precios[u.precios["ticker"].isin(tickers_sel)].merge(u.retornos, on=["fecha", "ticker"], how="left")
    columnas = {"ticker": "Ticker", "fecha": "Mes", "cierre": "Cierre US$", "apertura": "Apertura", "maximo": "Máximo",
                "minimo": "Mínimo", "volumen": "Volumen", "retorno": "Retorno mensual %"}
    tabla = (precios[[c for c in columnas if c in precios]].rename(columns=columnas)
             .sort_values(["Ticker", "Mes"], ascending=[True, False]).reset_index(drop=True))
    estilo = tabla.style.map(
        lambda v: "" if pd.isna(v) else f"color: {TOKENS['pos'] if v > 0 else TOKENS['neg'] if v < 0 else TOKENS['text_muted']}",
        subset=["Retorno mensual %"]) if "Retorno mensual %" in tabla else tabla
    st.dataframe(
        estilo, hide_index=True, row_height=34, height=520,
        column_config={
            "Ticker": st.column_config.TextColumn(pinned=True, width="small"),
            "Mes": st.column_config.DateColumn(format="DD/MM/YYYY"),
            **{c: st.column_config.NumberColumn(format="%.2f") for c in ("Cierre US$", "Apertura", "Máximo", "Mínimo")},
            "Volumen": st.column_config.NumberColumn(format="compact"),
            "Retorno mensual %": st.column_config.NumberColumn(format="%+.2f%%"),
        },
    )
    descarga, nombre_archivo = tabla, f"etfs_renta_fija_precios_{hoy:%Y%m%d}.csv"

# CSV con formato argentino: punto y coma, coma decimal y fechas DD/MM/AAAA (abre directo en Excel).
st.download_button(
    "Descargar vista (CSV)",
    descarga.to_csv(index=False, sep=";", decimal=",", date_format="%d/%m/%Y", float_format="%.4f").encode("utf-8-sig"),
    file_name=nombre_archivo, mime="text/csv", icon=":material/download:",
)

ui.footer(f"{len(res)} ETFs · Fuente: {ETFS_FI_XLSX.name} · Clases Acc: el precio refleja retorno total")
