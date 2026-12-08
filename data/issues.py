"""Series históricas de emisiones individuales (exportaciones de Cbonds).

Cada Excel trae en la primera fila el título del bono, por ejemplo
"Warner Media, 7.7% 1may2032, USD US00184AAG04", y en la segunda los encabezados
(Fecha, Bid, Ask, Indicativo, YTM Indicativo, G-spread, ...).
"""
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

from fca.config import CACHE_TTL, EMISIONES_DIR
from fca.data.cleaning import DataError, find_column, normalize_columns, to_date, to_number

_MESES_EN = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
# "<Emisor>, <cupón>% <d><mes><aaaa>, <moneda> <ISIN>"
_TITULO = re.compile(
    r"^(?P<emisor>.+?),\s*(?P<cupon>[\d.,]+)\s*%\s*(?P<dia>\d{1,2})(?P<mes>[a-z]{3})(?P<anio>\d{4}),"
    r"\s*(?P<moneda>[A-Z]{3})?\s*(?P<isin>[A-Z]{2}[A-Z0-9]{9}\d)?",
    re.IGNORECASE,
)

COLUMNS = {
    "fecha": ["Fecha", "Date"],
    "bid": ["Bid"],
    "ask": ["Ask"],
    "precio": ["Indicativo", "Indicative", "Price"],
    "ytm": ["YTM Indicativo", "YTM Indicative", "YTM"],
    "gspread": ["G-spread", "G spread"],
    "zspread": ["Z-spread", "Z spread"],
}


@dataclass
class Emision:
    archivo: str
    emisor: str
    cupon: float | None
    vencimiento: pd.Timestamp | None
    moneda: str
    isin: str
    serie: pd.DataFrame          # fecha, precio, ytm, gspread, ... (orden cronológico)
    dias_excluidos: int

    @property
    def nombre(self) -> str:
        partes = [self.emisor]
        if self.cupon is not None:
            partes.append(f"{self.cupon:g}%")
        if self.vencimiento is not None:
            partes.append(self.vencimiento.strftime("%d/%m/%Y"))
        return " ".join(partes)


def _parse_titulo(titulo: str, archivo: str) -> dict:
    m = _TITULO.match(titulo.strip())
    if not m:
        return {"emisor": titulo.strip() or Path(archivo).stem, "cupon": None, "vencimiento": None,
                "moneda": "", "isin": ""}
    mes = _MESES_EN.get(m["mes"].lower())
    venc = pd.Timestamp(int(m["anio"]), mes, int(m["dia"])) if mes else None
    return {
        "emisor": m["emisor"].strip(),
        "cupon": float(m["cupon"].replace(",", ".")),
        "vencimiento": venc,
        "moneda": (m["moneda"] or "").upper(),
        "isin": (m["isin"] or "").upper(),
    }


def _prepare(raw: pd.DataFrame, archivo: str) -> Emision:
    titulo = str(raw.iat[0, 0]) if raw.shape[0] else ""
    datos = normalize_columns(raw.iloc[2:].set_axis(raw.iloc[1].tolist(), axis=1))
    mapping = {n: c for n, cands in COLUMNS.items() if (c := find_column(datos, cands)) is not None}
    if not {"fecha", "ytm"} <= mapping.keys():
        raise DataError(f"'{archivo}' no tiene el formato de Cbonds esperado (faltan Fecha o YTM Indicativo).")

    serie = pd.DataFrame({n: datos[c] for n, c in mapping.items()})
    serie["fecha"] = to_date(serie["fecha"])
    for col in serie.columns.drop("fecha"):
        serie[col] = to_number(serie[col])
    serie = serie.dropna(subset=["fecha", "ytm"])

    # Los días sin bid ni ask son estimaciones aisladas de Cbonds que distorsionan la serie.
    excluidos = 0
    if {"bid", "ask"} <= set(serie.columns):
        sin_cotizacion = serie["bid"].isna() & serie["ask"].isna()
        excluidos = int(sin_cotizacion.sum())
        serie = serie[~sin_cotizacion]

    serie = serie.drop_duplicates("fecha").sort_values("fecha").reset_index(drop=True)
    if serie.empty:
        raise DataError(f"'{archivo}' no tiene cotizaciones válidas.")

    info = _parse_titulo(titulo, archivo)
    if not info["isin"] and "ISIN" in datos.columns:
        info["isin"] = str(datos["ISIN"].dropna().iloc[0]) if datos["ISIN"].notna().any() else ""
    return Emision(archivo=archivo, serie=serie, dias_excluidos=excluidos, **info)


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def _load_cached(path: str, mtime: float) -> Emision:
    return _prepare(pd.read_excel(path, header=None), Path(path).name)


def list_emisiones(folder: Path = EMISIONES_DIR) -> tuple[list[Emision], list[str]]:
    """Todas las emisiones de la carpeta, ordenadas por emisor, y los errores de lectura."""
    emisiones, errores = [], []
    if not folder.exists():
        return emisiones, errores
    for path in sorted(folder.glob("*.xlsx")):
        if path.name.startswith("~$"):
            continue
        try:
            emisiones.append(_load_cached(str(path), path.stat().st_mtime))
        except DataError as e:
            errores.append(str(e))
        except Exception:
            errores.append(f"No se pudo leer '{path.name}'.")
    return sorted(emisiones, key=lambda e: e.emisor.lower()), errores


@dataclass
class Resumen:
    ultimo: float
    fecha_ultimo: pd.Timestamp
    promedio: float
    minimo: float
    maximo: float
    inicio: float
    fecha_inicio: pd.Timestamp
    variacion_pb: float


def resumen(serie: pd.DataFrame, col: str) -> Resumen | None:
    """Estadísticas del período, como en el panel 'Resumen' del reporte."""
    s = serie.dropna(subset=[col])
    if s.empty:
        return None
    ultimo, inicio = s[col].iloc[-1], s[col].iloc[0]
    # YTM está en %: 1 pp = 100 pb. El G-spread ya está en pb.
    factor = 100 if col == "ytm" else 1
    return Resumen(
        ultimo=ultimo, fecha_ultimo=s["fecha"].iloc[-1],
        promedio=s[col].mean(), minimo=s[col].min(), maximo=s[col].max(),
        inicio=inicio, fecha_inicio=s["fecha"].iloc[0],
        variacion_pb=(ultimo - inicio) * factor,
    )
