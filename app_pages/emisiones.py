import pandas as pd
import streamlit as st

from fca import charts, ui
from fca.data import list_emisiones, resumen

ui.page_setup("Análisis de emisiones", "YTM y G-spread · Serie histórica diaria")

emisiones, errores = list_emisiones()
for error in errores:
    st.warning(error, icon=":material/warning:")
if not emisiones:
    st.info("Todavía no hay emisiones cargadas. Copiá las exportaciones de Cbonds (.xlsx) en data/emisiones/.",
            icon=":material/info:")
    st.stop()

PERIODOS = {"1M": pd.DateOffset(months=1), "3M": pd.DateOffset(months=3), "6M": pd.DateOffset(months=6),
            "1A": pd.DateOffset(years=1), "YTD": None, "Todo": None}
METRICAS = {
    "ytm": ("YTM indicativo (%)", "YTM (%)", ".2f", "%"),
    "gspread": ("G-spread vs. curva Treasury (pb)", "G-spread (pb)", ",.0f", "pb"),
}


def recortar(serie: pd.DataFrame, periodo: str) -> pd.DataFrame:
    fin = serie["fecha"].max()
    if periodo == "Todo":
        return serie
    desde = pd.Timestamp(fin.year, 1, 1) if periodo == "YTD" else fin - PERIODOS[periodo]
    return serie[serie["fecha"] >= desde]


def etiqueta(e) -> str:
    return f"{e.emisor} {e.cupon:g}% {e.vencimiento:%Y}" if e.cupon is not None and e.vencimiento is not None else e.emisor


tab_emision, tab_comparar = st.tabs([":material/query_stats: Por emisión", ":material/compare_arrows: Comparar emisiones"])

# ── Por emisión ──────────────────────────────────────────────────────────────
with tab_emision:
    c1, c2 = st.columns([3, 1.2], gap="large", vertical_alignment="bottom")
    idx = c1.segmented_control("Emisión", range(len(emisiones)), format_func=lambda i: etiqueta(emisiones[i]),
                               default=0, key="emision")
    periodo = c2.segmented_control("Período", list(PERIODOS), default="Todo", key="periodo_emision")
    elegida = emisiones[idx or 0]
    serie = recortar(elegida.serie, periodo or "Todo")

    ultimo = elegida.serie.iloc[-1]
    anios = (elegida.vencimiento - ultimo["fecha"]).days / 365.25 if elegida.vencimiento is not None else None
    ui.kpis([
        ("Emisión", elegida.emisor, f"ISIN {elegida.isin}" if elegida.isin else elegida.archivo),
        ("Cupón", f"{ui.fmt_es(elegida.cupon)}%" if elegida.cupon is not None else "—", elegida.moneda),
        ("Vencimiento", ui.fmt_date(elegida.vencimiento) if elegida.vencimiento is not None else "—",
         f"{ui.fmt_es(anios, 1)} años" if anios is not None else ""),
        ("Precio indicativo", ui.fmt_es(ultimo.get("precio")), f"al {ui.fmt_fecha_corta(ultimo['fecha'])}"),
    ])

    if serie.empty:
        st.info("No hay datos en el período elegido.", icon=":material/info:")
    else:
        for campo, (titulo, eje, fmt, unidad) in METRICAS.items():
            if campo not in serie or serie[campo].isna().all():
                continue
            ui.section(titulo.split(" (")[0])
            g, p = st.columns([3.2, 1], gap="medium")
            with g:
                ui.chart_head(titulo)
                st.altair_chart(charts.issue_history(serie, campo, eje, fmt), theme=None, width="stretch")
            with p:
                ui.summary_panel(resumen(serie, campo), unidad)

        nota = "Fuente: Cbonds, precio indicativo (estimación diaria)."
        if elegida.dias_excluidos:
            nota += f" Se excluyeron {elegida.dias_excluidos} días sin cotización bid/ask."
        st.html(f'<div class="fca-note">{ui.esc(nota)}</div>')

        with st.expander("Ver datos diarios", icon=":material/table:"):
            tabla = serie.sort_values("fecha", ascending=False).rename(columns={
                "fecha": "Fecha", "bid": "Bid", "ask": "Ask", "precio": "Indicativo",
                "ytm": "YTM %", "gspread": "G-spread (pb)", "zspread": "Z-spread (pb)"})
            st.dataframe(tabla, hide_index=True, height=360, column_config={
                "Fecha": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "YTM %": st.column_config.NumberColumn(format="%.2f%%"),
                "G-spread (pb)": st.column_config.NumberColumn(format="%.0f"),
                "Z-spread (pb)": st.column_config.NumberColumn(format="%.0f"),
            })
            st.download_button("Descargar (CSV)", tabla.to_csv(index=False).encode("utf-8-sig"),
                               file_name=f"{elegida.isin or 'emision'}_{periodo}.csv", mime="text/csv",
                               icon=":material/download:")

# ── Comparar emisiones ───────────────────────────────────────────────────────
with tab_comparar:
    c1, c2, c3 = st.columns([2.2, 0.9, 1.7], gap="large", vertical_alignment="bottom")
    idxs = c1.multiselect("Emisiones", range(len(emisiones)), default=list(range(len(emisiones))),
                          format_func=lambda i: etiqueta(emisiones[i]))
    elegidas = [emisiones[i] for i in idxs]
    metrica = c2.segmented_control("Métrica", list(METRICAS), default="ytm", key="metrica_cmp",
                                   format_func=lambda m: "YTM" if m == "ytm" else "G-spread")
    periodo_cmp = c3.segmented_control("Período", list(PERIODOS), default="1A", key="periodo_cmp")

    if not elegidas:
        st.info("Elegí al menos una emisión.", icon=":material/info:")
    else:
        metrica = metrica or "ytm"
        titulo, eje, fmt, unidad = METRICAS[metrica]
        partes = []
        for e in elegidas:
            s = recortar(e.serie, periodo_cmp or "Todo")[["fecha", metrica]].copy()
            s["emision"] = etiqueta(e)
            partes.append(s)
        ui.chart_head(titulo)
        st.altair_chart(charts.issues_compare(pd.concat(partes), metrica, eje, fmt), theme=None, width="stretch")
        st.caption("Clic en la leyenda para resaltar una emisión.")

        ui.section("Resumen comparativo")
        filas = []
        for e in elegidas:
            s = recortar(e.serie, periodo_cmp or "Todo")
            fila = {"Emisión": etiqueta(e), "ISIN": e.isin}
            for campo in METRICAS:
                r = resumen(s, campo)
                nombre = "YTM %" if campo == "ytm" else "G-spread"
                fila[f"{nombre} último"] = r.ultimo if r else None
                fila[f"{nombre} prom."] = r.promedio if r else None
                fila[f"Var. {nombre} (pb)"] = r.variacion_pb if r else None
            filas.append(fila)
        st.dataframe(pd.DataFrame(filas), hide_index=True, column_config={
            "YTM % último": st.column_config.NumberColumn(format="%.2f%%"),
            "YTM % prom.": st.column_config.NumberColumn(format="%.2f%%"),
            "Var. YTM % (pb)": st.column_config.NumberColumn("Var. YTM (pb)", format="%+.0f"),
            "G-spread último": st.column_config.NumberColumn("G-spread último (pb)", format="%.0f"),
            "G-spread prom.": st.column_config.NumberColumn("G-spread prom. (pb)", format="%.0f"),
            "Var. G-spread (pb)": st.column_config.NumberColumn(format="%+.0f"),
        })

ui.footer(f"{len(emisiones)} emisiones · Datos al {ui.fmt_fecha_corta(max(e.serie['fecha'].max() for e in emisiones))}")
