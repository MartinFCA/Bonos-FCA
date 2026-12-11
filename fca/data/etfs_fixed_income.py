"""ETFs UCITS de renta fija: lectura del libro "ETF - Fixed Income.xlsx".

Hojas que se usan (el resto, como las de gráficos, se ignora):
  Resumen             métricas por ETF; encabezados en la fila que empieza con "Ticker".
  Base 100            bloques horizontales rebasados a una fecha común, separados por columnas vacías.
  Retornos mensuales  matriz Fecha × Ticker con la variación mensual del precio de cierre.
  Precios             matriz Fecha × Ticker con el cierre mensual en USD.
  Datos completos     tabla normalizada con apertura, máximo, mínimo, cierre y volumen por mes.

La fila de encabezados se busca por contenido ("Ticker" o "Fecha" en la columna A) y no por
número de fila, así que agregar o quitar una fila de títulos arriba no rompe la lectura.
Solo Resumen es obligatoria; si falta otra hoja, la página muestra la sección vacía y un aviso.
"""
import datetime as dt
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import streamlit as st

from fca.config import CACHE_TTL, ETF_FAMILIAS, ETFS_FI_XLSX
from fca.data.cleaning import DataError, find_column, normalize_columns, to_date, to_number, to_text

RESUMEN_COLUMNS = {
    "ticker": ["Ticker"],
    "nombre": ["Nombre", "Name"],
    "familia": ["Familia"],
    "inicio": ["Inicio serie"],
    "ultimo_dato": ["Ultimo Dato", "Último dato"],
    "precio_inicio": ["Precio inicio"],
    "precio_ultimo": ["Último precio", "Ultimo precio"],
    "rend_inicio": ["Rend. desde inicio"],
    "rend_ytd": ["Rend. YTD 2026", "Rend. YTD"],
    "rend_12m": ["Rend. 12m"],
    "volatilidad": ["Volatilidad anualizada", "Volatilidad"],
    "mejor_mes": ["Mejor mes"],
    "peor_mes": ["Peor mes"],
}
_PORCENTAJES = ["rend_inicio", "rend_ytd", "rend_12m", "volatilidad", "mejor_mes", "peor_mes"]

DETALLE_COLUMNS = {
    "ticker": ["Ticker"],
    "fecha": ["Mes"],
    "fecha_operacion": ["Fecha"],
    "cierre": ["Último", "Ultimo", "Cierre"],
    "apertura": ["Apertura"],
    "maximo": ["Máximo", "Maximo"],
    "minimo": ["Mínimo", "Minimo"],
    "volumen": ["Volumen"],
}

BLOQUE_TODOS = "Todos"


@dataclass
class BloqueBase100:
    nombre: str                  # "iBonds IG Corp", "Todos", ...
    titulo: str                  # título tal como figura en el Excel
    fecha_base: pd.Timestamp | None
    serie: pd.DataFrame          # largo: fecha, ticker, valor


@dataclass
class EtfUniverse:
    resumen: pd.DataFrame        # una fila por ETF (rendimientos y volatilidad en puntos porcentuales)
    bloques: list[BloqueBase100]
    retornos: pd.DataFrame       # largo: fecha, ticker, retorno (%)
    precios: pd.DataFrame        # largo: fecha, ticker, cierre, apertura, maximo, minimo, volumen
    ultimo_dato: pd.Timestamp | None
    base_ytd: pd.Timestamp | None
    base_12m: pd.Timestamp | None
    avisos: list[str] = field(default_factory=list)

    def bloque(self, nombre: str) -> BloqueBase100 | None:
        return next((b for b in self.bloques if b.nombre == nombre), None)


# ── Utilidades ───────────────────────────────────────────────────────────────


def _a_puntos(valores: pd.DataFrame) -> pd.DataFrame:
    """Pasa a puntos porcentuales un bloque de rendimientos.

    La escala se decide mirando todo el bloque junto y no columna por columna: un retorno
    mensual de 0,4 puntos es indistinguible de un 40% en decimales si se mira solo una columna.
    Ningún rendimiento de un ETF de renta fija supera el 150%, así que si todo el bloque está
    por debajo de 1,5 viene en decimales (formato % de Excel).
    """
    numeros = valores.apply(to_number)
    maximo = numeros.abs().max().max()
    return numeros * 100 if pd.notna(maximo) and maximo <= 1.5 else numeros


def normalizar_familia(valor) -> str | None:
    """Unifica los nombres de familia que usa cada hoja ("iBonds High Yield", "High Yield amplio", ...)."""
    if valor is None or pd.isna(valor):
        return None
    txt = re.sub(r"\s+", " ", str(valor)).strip().lower()
    if not txt:
        return None
    if "todos" in txt:
        return BLOQUE_TODOS
    if "ibonds" in txt and ("hy" in txt.split() or "high yield" in txt):
        return "iBonds HY"
    if "ibonds" in txt:
        return "iBonds IG Corp"
    if "amplio" in txt or txt.startswith("hy") or "high yield" in txt:
        return "HY amplio"
    return str(valor).strip()


def _fila_encabezado(raw: pd.DataFrame, etiqueta: str, hoja: str) -> int:
    col_a = raw.iloc[:, 0].astype("string").str.strip().str.lower()
    filas = col_a.index[col_a == etiqueta.lower()]
    if not len(filas):
        raise DataError(f"La hoja '{hoja}' no tiene una fila de encabezados que empiece con '{etiqueta}'.")
    return int(filas[0])


def _tabla(raw: pd.DataFrame, etiqueta: str, hoja: str) -> pd.DataFrame:
    """Recorta la hoja desde la fila de encabezados y descarta columnas sin título."""
    fila = _fila_encabezado(raw, etiqueta, hoja)
    tabla = raw.iloc[fila + 1:].set_axis(raw.iloc[fila].tolist(), axis=1)
    tabla = tabla.loc[:, [pd.notna(c) and str(c).strip() != "" for c in tabla.columns]]
    return normalize_columns(tabla).dropna(how="all")


def _matriz_larga(raw: pd.DataFrame, hoja: str, nombre_valor: str, tickers: set[str], avisos: list[str]) -> pd.DataFrame:
    """Hoja Fecha × Ticker → formato largo (fecha, ticker, valor), sin celdas vacías."""
    tabla = _tabla(raw, "Fecha", hoja)
    fecha_col = tabla.columns[0]
    tabla = tabla.assign(**{fecha_col: to_date(tabla[fecha_col])}).dropna(subset=[fecha_col])
    cols = [c for c in tabla.columns[1:] if str(c).strip()]
    desconocidos = sorted(set(cols) - tickers)
    if desconocidos:
        avisos.append(f"'{hoja}': columnas sin ETF en Resumen ({', '.join(desconocidos)}), se ignoran.")
    cols = [c for c in cols if c in tickers]
    largo = tabla.melt(id_vars=fecha_col, value_vars=cols, var_name="ticker", value_name=nombre_valor)
    largo[nombre_valor] = to_number(largo[nombre_valor])
    return (largo.rename(columns={fecha_col: "fecha"}).dropna(subset=[nombre_valor])
            .sort_values(["ticker", "fecha"]).reset_index(drop=True))


# ── Hojas ────────────────────────────────────────────────────────────────────


def _resumen(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, pd.Timestamp | None]]:
    # Fechas de referencia: celdas "Último dato:", "Base YTD", "Base 12m" seguidas de la fecha.
    fechas: dict[str, pd.Timestamp | None] = {"ultimo_dato": None, "base_ytd": None, "base_12m": None}
    claves = {"último dato": "ultimo_dato", "ultimo dato": "ultimo_dato", "base ytd": "base_ytd", "base 12m": "base_12m"}
    encabezado = _fila_encabezado(raw, "Ticker", "Resumen")
    for _, fila in raw.iloc[:encabezado].iterrows():
        valores = fila.tolist()
        for i, v in enumerate(valores[:-1]):
            if isinstance(v, str):
                txt = v.strip().lower()
                for clave, destino in claves.items():
                    if txt.startswith(clave):
                        fecha = pd.to_datetime(valores[i + 1], errors="coerce")
                        fechas[destino] = fecha if pd.notna(fecha) else None

    tabla = _tabla(raw, "Ticker", "Resumen")
    mapping = {n: c for n, cands in RESUMEN_COLUMNS.items() if (c := find_column(tabla, cands)) is not None}
    faltan = {"ticker", "familia"} - mapping.keys()
    if faltan:
        raise DataError(f"La hoja 'Resumen' no tiene las columnas: {', '.join(sorted(faltan))}.")

    df = pd.DataFrame({n: tabla[c] for n, c in mapping.items()})
    df["ticker"] = to_text(df["ticker"]).str.upper()
    # Las notas al pie de la hoja quedan en la columna Ticker con texto largo: se descartan.
    df = df[df["ticker"].str.fullmatch(r"[A-Z0-9.]{2,12}", na=False)].copy()
    if df.empty:
        raise DataError("La hoja 'Resumen' no tiene ETFs.")
    if df["ticker"].duplicated().any():
        raise DataError(f"Tickers repetidos en 'Resumen': {', '.join(df.loc[df['ticker'].duplicated(), 'ticker'])}.")

    df["familia"] = df["familia"].map(normalizar_familia)
    if "nombre" in df:
        df["nombre"] = to_text(df["nombre"])
        anio = df["nombre"].str.extract(r"\b(?:Dec|Dic)\w*\s+(20\d{2})", flags=re.IGNORECASE)[0]
        df["vencimiento"] = pd.to_numeric(anio, errors="coerce").astype("Int64")
    for col in ("inicio", "ultimo_dato"):
        if col in df:
            df[col] = to_date(df[col])
    for col in ("precio_inicio", "precio_ultimo"):
        if col in df:
            df[col] = to_number(df[col])
    pcts = [c for c in _PORCENTAJES if c in df]
    df[pcts] = _a_puntos(df[pcts])   # "n.d." y vacíos quedan NaN

    orden = {f: i for i, f in enumerate(ETF_FAMILIAS)}
    df["_orden"] = df["familia"].map(orden).fillna(len(orden))
    df = df.sort_values(["_orden"], kind="stable").drop(columns="_orden").reset_index(drop=True)
    return df, fechas


def _base100(raw: pd.DataFrame, tickers: set[str], avisos: list[str]) -> list[BloqueBase100]:
    """Bloques horizontales: columnas de tickers contiguas separadas por una columna vacía."""
    fila = _fila_encabezado(raw, "Fecha", "Base 100")
    encabezados = raw.iloc[fila].tolist()
    fechas = to_date(raw.iloc[fila + 1:, 0])
    validas = fechas.notna()

    rangos, actual = [], []
    for j, h in enumerate(encabezados[1:], start=1):
        if pd.notna(h) and str(h).strip():
            actual.append(j)
        elif actual:
            rangos.append(actual)
            actual = []
    if actual:
        rangos.append(actual)

    bloques = []
    for cols in rangos:
        titulo, fecha_base = "", None
        # Título y fecha base están en las filas de arriba, dentro de las columnas del bloque.
        for k in range(fila):
            for j in cols:
                v = raw.iat[k, j]
                if isinstance(v, str) and "base:" not in v.lower() and not titulo:
                    titulo = v.strip()
                elif isinstance(v, (pd.Timestamp, dt.datetime, dt.date)):
                    fecha_base = fecha_base or pd.Timestamp(v)
        nombre = normalizar_familia(titulo) or f"Bloque {len(bloques) + 1}"
        datos = raw.iloc[fila + 1:, cols][validas.to_numpy()]
        datos.columns = [str(encabezados[j]).strip().upper() for j in cols]
        datos.insert(0, "fecha", fechas[validas].to_numpy())
        ajenos = sorted(set(datos.columns[1:]) - tickers)
        if ajenos:
            avisos.append(f"'Base 100' ({titulo or nombre}): tickers sin fila en Resumen ({', '.join(ajenos)}).")
        largo = datos.melt(id_vars="fecha", var_name="ticker", value_name="valor")
        largo["valor"] = to_number(largo["valor"])
        largo = largo.dropna(subset=["valor"]).sort_values(["ticker", "fecha"]).reset_index(drop=True)
        if not largo.empty:
            bloques.append(BloqueBase100(nombre, titulo or nombre, fecha_base, largo))
    if not bloques:
        avisos.append("'Base 100' no tiene bloques con datos.")
    return bloques


def _detalle(raw: pd.DataFrame, tickers: set[str], avisos: list[str]) -> pd.DataFrame:
    tabla = _tabla(raw, "Ticker", "Datos completos")
    mapping = {n: c for n, cands in DETALLE_COLUMNS.items() if (c := find_column(tabla, cands)) is not None}
    if not {"ticker", "cierre"} <= mapping.keys() or not ({"fecha", "fecha_operacion"} & mapping.keys()):
        avisos.append("'Datos completos' no tiene Ticker, Fecha/Mes y Último: se usa solo la hoja Precios.")
        return pd.DataFrame()
    df = pd.DataFrame({n: tabla[c] for n, c in mapping.items()})
    df["ticker"] = to_text(df["ticker"]).str.upper()
    if "fecha" in df:
        df["fecha"] = to_date(df["fecha"])
    else:
        df["fecha"] = to_date(df["fecha_operacion"]) + pd.offsets.MonthEnd(0)
    for col in ("cierre", "apertura", "maximo", "minimo", "volumen"):
        if col in df:
            df[col] = to_number(df[col])
    df = df.dropna(subset=["ticker", "fecha", "cierre"])
    return df[df["ticker"].isin(tickers)].drop(columns=["fecha_operacion"], errors="ignore")


def _prepare(hojas: dict[str, pd.DataFrame]) -> EtfUniverse:
    por_nombre = {re.sub(r"\s+", " ", unicodedata.normalize("NFC", k)).strip().lower(): v for k, v in hojas.items()}
    avisos: list[str] = []

    if "resumen" not in por_nombre:
        raise DataError("El Excel de ETFs no tiene la hoja 'Resumen'.")
    resumen, fechas = _resumen(por_nombre["resumen"])
    tickers = set(resumen["ticker"])

    def hoja(nombre: str, fn, vacio):
        if nombre.lower() not in por_nombre:
            avisos.append(f"Falta la hoja '{nombre}'.")
            return vacio
        try:
            return fn(por_nombre[nombre.lower()])
        except DataError as e:
            avisos.append(str(e))
            return vacio

    bloques = hoja("Base 100", lambda r: _base100(r, tickers, avisos), [])
    retornos = hoja("Retornos mensuales", lambda r: _matriz_larga(r, "Retornos mensuales", "retorno", tickers, avisos),
                    pd.DataFrame(columns=["fecha", "ticker", "retorno"]))
    if not retornos.empty:
        retornos["retorno"] = _a_puntos(retornos[["retorno"]])["retorno"]
    cierres = hoja("Precios", lambda r: _matriz_larga(r, "Precios", "cierre", tickers, avisos),
                   pd.DataFrame(columns=["fecha", "ticker", "cierre"]))
    detalle = hoja("Datos completos", lambda r: _detalle(r, tickers, avisos), pd.DataFrame())

    # Precios: la hoja 'Precios' manda en el cierre; 'Datos completos' suma apertura, máximo, mínimo y volumen.
    if not detalle.empty:
        extra = detalle.drop(columns=[c for c in ("cierre",) if not cierres.empty], errors="ignore")
        precios = cierres.merge(extra, on=["fecha", "ticker"], how="left") if not cierres.empty else detalle
    else:
        precios = cierres
    precios = precios.sort_values(["ticker", "fecha"]).reset_index(drop=True)

    sin_precio = sorted(tickers - set(precios["ticker"])) if not precios.empty else sorted(tickers)
    if sin_precio:
        avisos.append(f"ETFs sin serie de precios: {', '.join(sin_precio)}.")
    sin_familia = resumen.loc[resumen["familia"].isna(), "ticker"].tolist()
    if sin_familia:
        avisos.append(f"ETFs sin familia en Resumen: {', '.join(sin_familia)}.")

    ultimo = fechas["ultimo_dato"]
    if ultimo is None and "ultimo_dato" in resumen:
        ultimo = resumen["ultimo_dato"].max()
    return EtfUniverse(resumen, bloques, retornos, precios, ultimo, fechas["base_ytd"], fechas["base_12m"], avisos)


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def _load_cached(path: str, mtime: float) -> EtfUniverse:
    try:
        hojas = pd.read_excel(path, sheet_name=None, header=None)
    except ValueError as e:
        raise DataError(f"No se pudo leer el Excel de ETFs: {e}") from None
    return _prepare(hojas)


def load_etfs_fixed_income(path: Path = ETFS_FI_XLSX) -> EtfUniverse:
    if not path.exists():
        raise DataError(f"No se encontró el archivo de ETFs de renta fija ({path.name}) en la carpeta data/.")
    return _load_cached(str(path), path.stat().st_mtime)
