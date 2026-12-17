"""Valores fijos del proyecto: rutas, catálogos válidos, sinónimos y marca.

Si aparece una zona o un canal con otra escritura, se agrega acá; la lógica no cambia.
"""
from pathlib import Path

# --- Rutas ---------------------------------------------------------------
RAIZ = Path(__file__).resolve().parents[2]
CSV_CRUDO = RAIZ / "data" / "raw" / "reclamos_ventas_cerveceria_brava.csv"
CACHE_GEMINI = RAIZ / "data" / "interim" / "gemini_cache.json"
CSV_FINAL = RAIZ / "data" / "processed" / "reclamos_enriquecidos.csv"

# --- Limpieza ------------------------------------------------------------
FORMATOS_FECHA = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%y")  # siempre día antes que mes

SIN_ZONA = "Sin zona"

# Valor canónico -> variantes. Se comparan sin mayúsculas, tildes, puntos ni espacios extra.
CANALES = {
    "On-Premise (Bares/Resto)": ["on-premise", "on-premise (bares/resto)"],
    "Distribuidor": ["distribuidor"],
    "Supermercado / Retail": ["retail", "supermercado / retail"],
}
ZONAS = {
    "CABA": ["caba", "capital federal"],
    "AMBA Norte": ["amba norte", "zona norte"],
    "AMBA Oeste": ["amba oeste", "zona oeste"],
    "AMBA Sur": ["amba sur", "zona sur"],
    "Interior": ["interior", "interior pais"],
}
PRODUCTOS = [
    "Brava IPA Barril 50L",
    "Brava Honey Barril 30L",
    "Brava Golden Lata 473ml (Pack x24)",
    "Brava Lager Sin Alcohol Lata 473ml (Pack x24)",
    "Brava Porter Botella 710ml (Caja x12)",
]
TEXTOS_SIN_COMENTARIO = ["n/a", "na", "-", "s/c", "sin comentario", "sin comentarios"]

# --- Enriquecimiento -----------------------------------------------------
SIN_RECLAMO = "Consulta/Sin Reclamo"
CATEGORIAS = ["Logística/Entrega", "Calidad de Producto", "Facturación", "Quiebre de Stock", SIN_RECLAMO]
SENTIMIENTOS = ["Positivo", "Neutro", "Negativo"]
URGENCIAS = ["Alta", "Media", "Baja"]
VENTA_AFECTADA = ["Sí", "No"]
MODELO_GEMINI = "gemini-3.1-flash-lite"

# --- Marca ---------------------------------------------------------------
AMBAR = "#D97706"
NEGRO_MALTA = "#1C1917"
CREMA = "#F5F5F4"
PIZARRA = "#57534E"
