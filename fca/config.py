"""Configuración central: rutas de datos y sistema de diseño de FCA.

Todo lo que dependa del entorno (rutas, colores, nombres de archivo) vive acá,
para que cambiar de origen de datos o de dominio no obligue a tocar las páginas.
"""
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

BONOS_XLSX = DATA_DIR / "bonos.xlsx"
ETFS_XLSX = DATA_DIR / "etfs.xlsx"
ETFS_FI_XLSX = DATA_DIR / "etfs_fixed_income.xlsx"
MARKET_VIEWS_DIR = DATA_DIR / "market_views"
EMISIONES_DIR = DATA_DIR / "emisiones"

# Tiempo máximo que un archivo queda en caché aunque no cambie (segundos).
CACHE_TTL = 3600

# ── Sistema de diseño "Institutional Dark" ────────────────────────────────────
# Los colores de fondo, texto y acento se repiten en .streamlit/config.toml.
TOKENS = {
    # Superficies (de más profunda a más elevada)
    "bg": "#0B0F17",
    "surface": "#111827",
    "surface_2": "#0F1623",
    "raised": "#162033",
    # Bordes
    "border": "#1E293B",
    "border_strong": "#334155",
    # Texto
    "text": "#E5E7EB",
    "text_muted": "#94A3B8",
    "text_dim": "#64748B",
    # Acentos
    "gold": "#D4AF37",
    "amber": "#F59E0B",
    "steel": "#38BDF8",
    # Semánticos
    "pos": "#10B981",
    "neg": "#EF4444",
    # Gráficos
    "grid": "rgba(255,255,255,0.06)",
    "axis": "#1E293B",
    # Tipografía
    "font_ui": "'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif",
    "font_mono": "'JetBrains Mono', 'IBM Plex Mono', ui-monospace, 'Cascadia Mono', Consolas, monospace",
}

# Alias con los nombres que usaba la versión anterior (compatibilidad).
BRAND = {
    **TOKENS,
    "navy": TOKENS["surface"],
    "navy_light": TOKENS["raised"],
    "card": TOKENS["surface"],
    "muted": TOKENS["text_muted"],
    "font": TOKENS["font_ui"],
}

# Colores por segmento de crédito: acero para IG, dorado para HY.
SEGMENT_COLORS = {"IG": TOKENS["steel"], "HY": TOKENS["gold"]}
SEGMENT_LABELS = {"IG": "Investment Grade", "HY": "High Yield"}

# Familias de ETFs de renta fija (orden de presentación) y su color.
ETF_FAMILIAS = ["iBonds IG Corp", "iBonds HY", "HY amplio"]
ETF_FAMILY_COLORS = {"iBonds IG Corp": TOKENS["steel"], "iBonds HY": TOKENS["gold"], "HY amplio": "#A78BFA"}

# Paleta categórica para series múltiples (comparaciones).
SERIES_COLORS = [TOKENS["steel"], TOKENS["gold"], TOKENS["pos"], "#A78BFA", TOKENS["neg"], TOKENS["text_muted"]]

# Buy = comprar, Hold = mantener, Done = cerrado (se excluye del dashboard).
DECISION_COLORS = {"Buy": TOKENS["pos"], "Hold": TOKENS["amber"], "Done": TOKENS["text_dim"]}
DECISION_EXCLUIDA = "Done"
