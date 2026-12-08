"""Gráficos con Altair (Vega-Lite).

Altair ya viene con Streamlit: no suma dependencias, se renderiza en el navegador
y arranca mucho más rápido que Plotly. Todos los gráficos comparten el mismo estilo.
"""
import altair as alt
import pandas as pd

from fca.config import BRAND, SEGMENT_COLORS, SEGMENT_LABELS

_SEGMENTS = list(SEGMENT_COLORS)
_SEGMENT_SCALE = alt.Scale(domain=_SEGMENTS, range=[SEGMENT_COLORS[s] for s in _SEGMENTS])
_SEGMENT_LEGEND = alt.Legend(
    title=None, orient="top", direction="horizontal", symbolType="circle",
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
    font = "Source Sans, Source Sans Pro, Segoe UI, sans-serif"
    return (
        chart.properties(height=height, background="transparent")
        .configure(font=font, locale=_LOCALE_ES)
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=BRAND["muted"], titleColor=BRAND["muted"], labelFontSize=12, titleFontSize=12,
            titleFontWeight=600, gridColor="#E9ECF2", domainColor=BRAND["border"], tickColor=BRAND["border"],
        )
        .configure_legend(labelColor=BRAND["text"], labelFontSize=13, symbolSize=120, padding=4)
    )


def yield_curve(bonds: pd.DataFrame, curve: pd.DataFrame, height: int = 520) -> alt.TopLevelMixin:
    """Bonos individuales (puntos) y tendencia cuadrática por segmento (líneas)."""
    seleccion = alt.selection_point(fields=["segment"], bind="legend")
    # Zoom solo con Shift + rueda, para no interferir con el scroll de la página.
    zoom = alt.selection_interval(bind="scales", encodings=["x", "y"], zoom="wheel![event.shiftKey]")
    opacidad = alt.condition(seleccion, alt.value(1), alt.value(0.12))
    color = alt.Color("segment:N", scale=_SEGMENT_SCALE, legend=_SEGMENT_LEGEND)
    x = alt.X("maturity:T", title="Vencimiento", axis=alt.Axis(format="%Y", tickCount="year"))
    y = alt.Y("ytw:Q", title="YTW (%)", scale=alt.Scale(zero=False), axis=alt.Axis(format=".1f"))

    lineas = (
        alt.Chart(curve).mark_line(strokeWidth=2.5, interpolate="monotone")
        .encode(x=x, y=y, color=color, opacity=opacidad)
    )

    tooltip = [
        alt.Tooltip("issuer:N", title="Emisor"),
        alt.Tooltip("rating:N", title="Rating"),
        alt.Tooltip("ytw:Q", title="YTW %", format=".2f"),
        alt.Tooltip("coupon:Q", title="Cupón %", format=".2f"),
        alt.Tooltip("maturity:T", title="Vencimiento", format="%d/%m/%Y"),
    ]
    for col, title, fmt in [("price", "Precio", ".2f"), ("ytw_change", "Δ YTW 1M (pp)", "+.2f"), ("decision", "Decisión", None)]:
        if col in bonds:
            tooltip.append(alt.Tooltip(f"{col}:{'N' if fmt is None else 'Q'}", title=title, **({"format": fmt} if fmt else {})))

    puntos = (
        alt.Chart(bonds).mark_circle(size=90, stroke="white", strokeWidth=1.2)
        .encode(x=x, y=y, color=color, opacity=opacidad, tooltip=tooltip)
    )

    return _style((lineas + puntos).add_params(seleccion, zoom), height)


def ytw_movers(bonds: pd.DataFrame, n: int = 12, height: int = 380) -> alt.TopLevelMixin:
    """Bonos con mayor variación de YTW contra el mes anterior."""
    df = bonds.dropna(subset=["ytw_change"]).copy()
    df["abs_change"] = df["ytw_change"].abs()
    df = df.nlargest(n, "abs_change")
    df["etiqueta"] = df["emisor"] + " " + df["maturity"].dt.strftime("%m/%y")

    return _style(
        alt.Chart(df).mark_bar(cornerRadiusEnd=3, height=16)
        .encode(
            x=alt.X("ytw_change:Q", title="Variación de YTW vs. mes anterior (pp)", axis=alt.Axis(format="+.2f")),
            y=alt.Y("etiqueta:N", title=None, sort=alt.EncodingSortField("ytw_change", order="descending")),
            color=alt.condition("datum.ytw_change > 0", alt.value("#B5473A"), alt.value("#1E8E5A")),
            tooltip=[
                alt.Tooltip("issuer:N", title="Emisor"),
                alt.Tooltip("ytw_prev:Q", title="YTW mes anterior %", format=".2f"),
                alt.Tooltip("ytw:Q", title="YTW actual %", format=".2f"),
                alt.Tooltip("ytw_change:Q", title="Variación (pp)", format="+.2f"),
            ],
        ),
        height,
    )


def etf_curve(etfs: pd.DataFrame, height: int = 360) -> alt.TopLevelMixin:
    """YTW de los ETFs de vencimiento fijo según año de vencimiento."""
    df = etfs.dropna(subset=["vto", "ytw"])
    base = alt.Chart(df).encode(
        x=alt.X("vto:O", title="Año de vencimiento", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("ytw:Q", title="YTW (%)", scale=alt.Scale(zero=False), axis=alt.Axis(format=".1f")),
        color=alt.Color("segment:N", scale=_SEGMENT_SCALE, legend=_SEGMENT_LEGEND),
    )
    lineas = base.mark_line(strokeWidth=2.5)
    puntos = base.mark_circle(size=110, stroke="white", strokeWidth=1.2).encode(
        tooltip=[
            alt.Tooltip("ticker:N", title="Ticker"),
            alt.Tooltip("ytw:Q", title="YTW %", format=".2f"),
            alt.Tooltip("ter:Q", title="TER %", format=".2f"),
        ]
    )
    etiquetas = base.mark_text(dy=-14, fontSize=11, fontWeight=600).encode(text="ticker:N")
    return _style(lineas + puntos + etiquetas, height)


def _hover_layers(base: alt.Chart, field: str, tooltip: list) -> list:
    """Línea vertical y punto que siguen al mouse, con el detalle del día."""
    hover = alt.selection_point(fields=["fecha"], nearest=True, on="pointerover", empty=False, clear="pointerout")
    regla = (
        base.mark_rule(color=BRAND["muted"], strokeWidth=1, strokeDash=[2, 2])
        .encode(opacity=alt.condition(hover, alt.value(0.8), alt.value(0)), tooltip=tooltip)
        .add_params(hover)
    )
    punto = base.mark_circle(size=60, stroke="white", strokeWidth=1.5).encode(
        y=f"{field}:Q", opacity=alt.condition(hover, alt.value(1), alt.value(0)),
    )
    return [regla, punto]


def issue_history(serie: pd.DataFrame, field: str, titulo_eje: str, fmt: str, height: int = 380) -> alt.TopLevelMixin:
    """Serie diaria de una emisión (YTM o G-spread) con la línea de promedio del período."""
    df = serie.dropna(subset=[field])
    promedio = df[field].mean()
    x = alt.X("fecha:T", title=None, axis=alt.Axis(format="%b %y", labelAngle=0, tickCount=8))
    y = alt.Y(f"{field}:Q", title=titulo_eje, scale=alt.Scale(zero=False), axis=alt.Axis(format=fmt))
    base = alt.Chart(df).encode(x=x)

    area = base.mark_area(
        color=alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0,
                           stops=[alt.GradientStop(color="white", offset=0),
                                  alt.GradientStop(color="#C9D3E6", offset=1)]),
        opacity=0.55,
    ).encode(y=y, y2=alt.datum(df[field].min()))
    linea = base.mark_line(color=BRAND["navy"], strokeWidth=1.8).encode(y=y)
    prom = (
        alt.Chart(pd.DataFrame({"v": [promedio]})).mark_rule(color=BRAND["gold"], strokeDash=[6, 4], strokeWidth=1.8)
        .encode(y="v:Q")
    )
    prom_txt = (
        alt.Chart(pd.DataFrame({"v": [promedio], "f": [df["fecha"].max()], "t": ["Promedio del período"]}))
        .mark_text(align="right", dy=-8, color=BRAND["gold"], fontSize=11, fontWeight=600)
        .encode(y="v:Q", x="f:T", text="t:N")
    )
    ultimo = base.transform_window(rank="rank()", sort=[alt.SortField("fecha", order="descending")]) \
        .transform_filter("datum.rank == 1").mark_circle(size=70, color=BRAND["navy"], stroke="white", strokeWidth=1.5) \
        .encode(y=y)

    tooltip = [alt.Tooltip("fecha:T", title="Fecha", format="%d/%m/%Y"),
               alt.Tooltip(f"{field}:Q", title=titulo_eje, format=fmt)]
    if "precio" in df:
        tooltip.append(alt.Tooltip("precio:Q", title="Precio", format=".2f"))
    capas = [area, linea, prom, prom_txt, ultimo, *_hover_layers(base, field, tooltip)]
    return _style(alt.layer(*capas), height)


def issues_compare(series: pd.DataFrame, field: str, titulo_eje: str, fmt: str, height: int = 420) -> alt.TopLevelMixin:
    """Varias emisiones superpuestas; `series` tiene columnas fecha, emision y el campo."""
    seleccion = alt.selection_point(fields=["emision"], bind="legend")
    base = alt.Chart(series.dropna(subset=[field])).encode(
        x=alt.X("fecha:T", title=None, axis=alt.Axis(format="%b %y", labelAngle=0, tickCount=8)),
        y=alt.Y(f"{field}:Q", title=titulo_eje, scale=alt.Scale(zero=False), axis=alt.Axis(format=fmt)),
        color=alt.Color("emision:N", title=None, legend=alt.Legend(orient="top", direction="horizontal"),
                        scale=alt.Scale(range=[BRAND["navy"], BRAND["gold"], "#1E8E5A", "#B5473A", "#6B7489", "#2E5C9A"])),
        opacity=alt.condition(seleccion, alt.value(1), alt.value(0.15)),
        tooltip=[alt.Tooltip("emision:N", title="Emisión"), alt.Tooltip("fecha:T", title="Fecha", format="%d/%m/%Y"),
                 alt.Tooltip(f"{field}:Q", title=titulo_eje, format=fmt)],
    )
    return _style(base.mark_line(strokeWidth=1.8).add_params(seleccion), height)
