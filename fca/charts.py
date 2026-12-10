"""Gráficos con Altair (Vega-Lite) y una plantilla única de renta fija "Institutional Dark".

Se usa Altair y no Plotly: ya viene con Streamlit (sin dependencias extra), se
dibuja en el navegador y carga bastante más rápido. La plantilla replica lo que
se pediría a un template de Plotly: fondo transparente, grilla horizontal casi
invisible, ejes sin líneas gruesas, números en fuente monoespaciada, etiquetas
directas sobre las curvas y tooltips tipo terminal (estilados en fca/ui.py).
"""
import altair as alt
import pandas as pd

from fca.config import SEGMENT_COLORS, SEGMENT_LABELS, SERIES_COLORS, TOKENS

T = TOKENS
_MONO = "JetBrains Mono, IBM Plex Mono, Consolas, monospace"
_UI = "Inter, Segoe UI, sans-serif"

_SEGMENTS = list(SEGMENT_COLORS)
_SEGMENT_SCALE = alt.Scale(domain=_SEGMENTS, range=[SEGMENT_COLORS[s] for s in _SEGMENTS])
_SEGMENT_LEGEND = alt.Legend(
    title=None, orient="top", direction="horizontal", symbolType="circle", symbolSize=70,
    labelExpr="".join(f"datum.label == '{k}' ? '{v}' : " for k, v in SEGMENT_LABELS.items()) + "datum.label",
)

# Formato argentino en ejes y tooltips: meses en castellano, coma decimal, punto de miles.
_LOCALE_ES = {
    "number": {"decimal": ",", "thousands": ".", "grouping": [3], "currency": ["$", ""]},
    "time": {
        "dateTime": "%A, %e de %B de %Y, %X", "date": "%d/%m/%Y", "time": "%H:%M:%S",
        "periods": ["AM", "PM"],
        "days": ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"],
        "shortDays": ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"],
        "months": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                   "septiembre", "octubre", "noviembre", "diciembre"],
        "shortMonths": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"],
    },
}


def _style(chart: alt.TopLevelMixin, height: int) -> alt.TopLevelMixin:
    """Plantilla común a todos los gráficos."""
    return (
        chart.properties(height=height, background="transparent", padding={"left": 4, "right": 12, "top": 6, "bottom": 4})
        .configure(font=_UI, locale=_LOCALE_ES)
        .configure_view(stroke=None)
        .configure_axis(
            labelFont=_MONO, labelFontSize=10.5, labelColor=T["text_dim"], labelPadding=6,
            titleFont=_UI, titleFontSize=10.5, titleFontWeight=600, titleColor=T["text_muted"], titlePadding=10,
            grid=False, domain=False, ticks=False,
        )
        .configure_axisY(grid=True, gridColor=T["grid"], gridWidth=1)
        .configure_axisX(domain=True, domainColor=T["border"], domainWidth=1)
        .configure_legend(labelColor=T["text_muted"], labelFont=_UI, labelFontSize=11.5, padding=2, offset=4)
        .configure_text(font=_MONO)
    )


def _x_fecha(title=None, fmt="%b %y"):
    return alt.X("fecha:T", title=title, axis=alt.Axis(format=fmt, labelAngle=0, tickCount=8, labelOverlap=True))


# ── Curva de rendimiento ─────────────────────────────────────────────────────


def yield_curve(bonds: pd.DataFrame, curve: pd.DataFrame, height: int = 520, highlight: int | None = None,
                n_labels: int = 4) -> alt.TopLevelMixin:
    """Bonos individuales (puntos), tendencia cuadrática por segmento (líneas) y etiquetas directas.

    highlight: índice (en `bonds`) del bono a resaltar con un anillo dorado.
    n_labels: cuántos bonos de mayor YTW se etiquetan directamente sobre el gráfico.
    """
    seleccion = alt.selection_point(fields=["segment"], bind="legend")
    # Zoom solo con Shift + rueda, para no interferir con el scroll de la página.
    zoom = alt.selection_interval(bind="scales", encodings=["x", "y"], zoom="wheel![event.shiftKey]")
    opacidad = alt.condition(seleccion, alt.value(1), alt.value(0.1))
    color = alt.Color("segment:N", scale=_SEGMENT_SCALE, legend=_SEGMENT_LEGEND)
    x = alt.X("maturity:T", title="VENCIMIENTO", axis=alt.Axis(format="%Y", tickCount="year"))
    y = alt.Y("ytw:Q", title="YTW (%)", scale=alt.Scale(zero=False, padding=12), axis=alt.Axis(format=".1f"))

    lineas = alt.Chart(curve).mark_line(strokeWidth=2, interpolate="monotone").encode(x=x, y=y, color=color, opacity=opacidad)

    # Etiqueta al final de cada curva: "IG 5,8%"
    fin = curve.sort_values("maturity").groupby("segment", as_index=False).last()
    fin["txt"] = fin["segment"] + " " + fin["ytw"].map(lambda v: f"{v:.1f}".replace(".", ",")) + "%"
    fin_txt = alt.Chart(fin).mark_text(align="right", dx=-2, dy=-12, fontSize=11, fontWeight=600).encode(
        x=x, y=y, text="txt:N", color=alt.Color("segment:N", scale=_SEGMENT_SCALE, legend=None), opacity=opacidad,
    )

    tooltip = [alt.Tooltip("issuer:N", title="Emisor")]
    for col, title, kind, fmt in [
        ("isin", "ISIN", "N", None), ("rating", "Rating", "N", None), ("coupon", "Cupón %", "Q", ".3f"),
        ("maturity", "Vencimiento", "T", "%d/%m/%Y"), ("price", "Precio", "Q", ".2f"), ("ytw", "YTW %", "Q", ".2f"),
        ("ytw_change", "Δ YTW 1M (pp)", "Q", "+.2f"), ("gspread", "G-spread (pb)", "Q", ",.0f"), ("decision", "Decisión", "N", None),
    ]:
        if col in bonds:
            tooltip.append(alt.Tooltip(f"{col}:{kind}", title=title, **({"format": fmt} if fmt else {})))

    puntos = alt.Chart(bonds).mark_circle(size=64, stroke=T["bg"], strokeWidth=1).encode(
        x=x, y=y, color=color, opacity=alt.condition(seleccion, alt.value(0.92), alt.value(0.08)), tooltip=tooltip,
    )

    # Etiquetas directas de los bonos de mayor rendimiento.
    # Un rótulo por emisor, para que dos bonos del mismo emisor no se encimen.
    top = bonds.sort_values("ytw", ascending=False).drop_duplicates("emisor").head(n_labels).assign(
        txt=lambda d: d["emisor"] + "  " + d["ytw"].map(lambda v: f"{v:.2f}".replace(".", ",")) + "%")
    top_txt = alt.Chart(top).mark_text(align="left", dx=8, dy=-2, fontSize=10.5, color=T["text_muted"]).encode(
        x=x, y=y, text="txt:N", opacity=opacidad)

    capas = [lineas, puntos, top_txt, fin_txt]
    if highlight is not None and highlight in bonds.index:
        sel = bonds.loc[[highlight]]
        capas.append(alt.Chart(sel).mark_circle(size=420, filled=False, stroke=T["gold"], strokeWidth=2).encode(x=x, y=y))
    return _style(alt.layer(*capas).add_params(seleccion, zoom), height)


# ── Variaciones mensuales ────────────────────────────────────────────────────


def ytw_movers(bonds: pd.DataFrame, n: int = 12, height: int = 380) -> alt.TopLevelMixin:
    """Bonos con mayor variación de YTW contra el mes anterior (rojo: sube el rendimiento, cae el precio)."""
    df = bonds.dropna(subset=["ytw_change"]).copy()
    df["abs_change"] = df["ytw_change"].abs()
    df = df.nlargest(n, "abs_change")
    df["etiqueta"] = df["emisor"] + " " + df["maturity"].dt.strftime("%m/%y")
    df["txt"] = df["ytw_change"].map(lambda v: f"{v:+.2f}".replace(".", ","))

    orden = df.sort_values("ytw_change", ascending=False)["etiqueta"].tolist()
    y = alt.Y("etiqueta:N", title=None, sort=orden,
              axis=alt.Axis(labelFont=_UI, labelFontSize=11.5, labelColor=T["text_muted"], labelLimit=220))
    x = alt.X("ytw_change:Q", title="Δ YTW VS. MES ANTERIOR (PP)", axis=alt.Axis(format="+.2f", grid=True, gridColor=T["grid"]))
    base = alt.Chart(df).encode(y=y, x=x)
    barras = base.mark_bar(cornerRadiusEnd=2, height=12).encode(
        color=alt.condition("datum.ytw_change > 0", alt.value(T["neg"]), alt.value(T["pos"])),
        tooltip=[
            alt.Tooltip("issuer:N", title="Emisor"),
            alt.Tooltip("ytw_prev:Q", title="YTW mes ant. %", format=".2f"),
            alt.Tooltip("ytw:Q", title="YTW actual %", format=".2f"),
            alt.Tooltip("ytw_change:Q", title="Δ (pp)", format="+.2f"),
        ],
    )
    # Valor de cada barra: las subas al final de la barra; las bajas junto al cero, para no pisar el eje Y.
    sube = base.transform_filter("datum.ytw_change > 0").mark_text(align="left", dx=6, fontSize=10.5, color=T["text_muted"]) \
        .encode(text="txt:N")
    baja = base.transform_filter("datum.ytw_change <= 0").mark_text(align="left", dx=6, fontSize=10.5, color=T["text_muted"]) \
        .encode(text="txt:N", x=alt.datum(0))
    cero = alt.Chart(pd.DataFrame({"v": [0]})).mark_rule(color=T["border_strong"]).encode(x="v:Q")
    return _style(alt.layer(cero, barras, sube, baja), height)


# ── ETFs ─────────────────────────────────────────────────────────────────────


def etf_curve(etfs: pd.DataFrame, height: int = 360) -> alt.TopLevelMixin:
    """YTW de los ETFs de vencimiento fijo según año de vencimiento, con ticker directo sobre cada punto."""
    df = etfs.dropna(subset=["vto", "ytw"])
    color = alt.Color("segment:N", scale=_SEGMENT_SCALE, legend=_SEGMENT_LEGEND)
    base = alt.Chart(df).encode(
        x=alt.X("vto:O", title="AÑO DE VENCIMIENTO", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("ytw:Q", title="YTW (%)", scale=alt.Scale(zero=False, padding=16), axis=alt.Axis(format=".1f")),
        color=color,
    )
    lineas = base.mark_line(strokeWidth=2)
    puntos = base.mark_circle(size=80, stroke=T["bg"], strokeWidth=1.2, opacity=1).encode(
        tooltip=[alt.Tooltip("ticker:N", title="Ticker"), alt.Tooltip("segment:N", title="Segmento"),
                 alt.Tooltip("vto:O", title="Vencimiento"), alt.Tooltip("ytw:Q", title="YTW %", format=".2f"),
                 alt.Tooltip("ter:Q", title="TER %", format=".2f")]
    )
    etiquetas = base.mark_text(dy=-13, fontSize=10.5, fontWeight=600).encode(text="ticker:N")
    return _style(alt.layer(lineas, puntos, etiquetas), height)


# ── Series históricas de emisiones ───────────────────────────────────────────


def _hover_layers(base: alt.Chart, field: str, tooltip: list, color: str) -> list:
    """Línea vertical y punto que siguen al mouse, con el detalle del día."""
    hover = alt.selection_point(fields=["fecha"], nearest=True, on="pointerover", empty=False, clear="pointerout")
    regla = (
        base.mark_rule(color=T["text_dim"], strokeWidth=1, strokeDash=[3, 3])
        .encode(opacity=alt.condition(hover, alt.value(0.9), alt.value(0)), tooltip=tooltip)
        .add_params(hover)
    )
    punto = base.mark_circle(size=54, color=color, stroke=T["bg"], strokeWidth=1.5).encode(
        y=f"{field}:Q", opacity=alt.condition(hover, alt.value(1), alt.value(0)),
    )
    return [regla, punto]


def issue_history(serie: pd.DataFrame, field: str, titulo_eje: str, fmt: str, height: int = 380) -> alt.TopLevelMixin:
    """Serie diaria de una emisión (YTM o G-spread) con promedio del período y último valor rotulado."""
    df = serie.dropna(subset=[field])
    promedio = df[field].mean()
    color = T["steel"]
    y = alt.Y(f"{field}:Q", title=titulo_eje.upper(), scale=alt.Scale(zero=False, padding=10), axis=alt.Axis(format=fmt))
    base = alt.Chart(df).encode(x=_x_fecha())

    area = base.mark_area(
        color=alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0,
                           stops=[alt.GradientStop(color="rgba(56,189,248,0)", offset=0),
                                  alt.GradientStop(color="rgba(56,189,248,0.22)", offset=1)]),
    ).encode(y=y, y2=alt.datum(df[field].min()))
    linea = base.mark_line(color=color, strokeWidth=1.6).encode(y=y)

    prom_df = pd.DataFrame({"v": [promedio], "f": [df["fecha"].min()], "t": ["PROMEDIO DEL PERÍODO"]})
    prom = alt.Chart(prom_df).mark_rule(color=T["gold"], strokeDash=[5, 4], strokeWidth=1.4).encode(y="v:Q")
    prom_txt = alt.Chart(prom_df).mark_text(align="left", dx=4, dy=-8, color=T["gold"], fontSize=10, fontWeight=600, font=_UI) \
        .encode(y="v:Q", x="f:T", text="t:N")

    ult = df.iloc[[-1]].assign(txt=lambda d: d[field].map(
        lambda v: (f"{v:,.2f}" if fmt.endswith("2f") else f"{v:,.0f}").replace(",", "§").replace(".", ",").replace("§", ".")))
    ult_pt = alt.Chart(ult).mark_circle(size=60, color=color, stroke=T["bg"], strokeWidth=1.5).encode(x="fecha:T", y=f"{field}:Q")
    ult_txt = alt.Chart(ult).mark_text(align="right", dx=-8, dy=-12, fontSize=12, fontWeight=700, color=T["text"]) \
        .encode(x="fecha:T", y=f"{field}:Q", text="txt:N")

    tooltip = [alt.Tooltip("fecha:T", title="Fecha", format="%d/%m/%Y"),
               alt.Tooltip(f"{field}:Q", title=titulo_eje, format=fmt)]
    for col, title, f in [("precio", "Precio", ".2f"), ("bid", "Bid", ".3f"), ("ask", "Ask", ".3f")]:
        if col in df:
            tooltip.append(alt.Tooltip(f"{col}:Q", title=title, format=f))
    capas = [area, linea, prom, prom_txt, ult_pt, ult_txt, *_hover_layers(base, field, tooltip, color)]
    return _style(alt.layer(*capas), height)


def issues_compare(series: pd.DataFrame, field: str, titulo_eje: str, fmt: str, height: int = 420) -> alt.TopLevelMixin:
    """Varias emisiones superpuestas con su nombre y último valor al final de cada línea."""
    df = series.dropna(subset=[field])
    seleccion = alt.selection_point(fields=["emision"], bind="legend")
    color = alt.Color("emision:N", title=None, scale=alt.Scale(range=SERIES_COLORS),
                      legend=alt.Legend(orient="top-left", direction="horizontal", symbolType="stroke", symbolStrokeWidth=3))
    opacidad = alt.condition(seleccion, alt.value(1), alt.value(0.12))
    y = alt.Y(f"{field}:Q", title=titulo_eje.upper(), scale=alt.Scale(zero=False, padding=10), axis=alt.Axis(format=fmt))
    lineas = alt.Chart(df).mark_line(strokeWidth=1.6).encode(
        x=_x_fecha(), y=y, color=color, opacity=opacidad,
        tooltip=[alt.Tooltip("emision:N", title="Emisión"), alt.Tooltip("fecha:T", title="Fecha", format="%d/%m/%Y"),
                 alt.Tooltip(f"{field}:Q", title=titulo_eje, format=fmt)],
    )
    fin = df.sort_values("fecha").groupby("emision", as_index=False).last()
    fin["txt"] = fin[field].map(
        lambda v: (f"{v:,.2f}" if fmt.endswith("2f") else f"{v:,.0f}").replace(",", "§").replace(".", ",").replace("§", "."))
    fin_txt = alt.Chart(fin).mark_text(align="right", dx=-6, dy=-10, fontSize=11, fontWeight=700).encode(
        x="fecha:T", y=f"{field}:Q", text="txt:N", color=color, opacity=opacidad)
    return _style(alt.layer(lineas, fin_txt).add_params(seleccion), height)
