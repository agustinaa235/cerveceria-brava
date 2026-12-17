"""Limpieza de reclamos: una función por regla, todas DataFrame -> DataFrame.

Ninguna modifica el DataFrame que recibe, así que se pueden usar sueltas,
reordenar o encadenar con `.pipe()`. `limpiar` es solo la secuencia completa.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from brava import constants as c


# --- Utilidades ----------------------------------------------------------
def cargar_crudo(ruta: str | Path = c.CSV_CRUDO) -> pd.DataFrame:
    """Lee todo como texto, sin que pandas convierta 'N/A' o vacíos por su cuenta."""
    return pd.read_csv(ruta, encoding="utf-8-sig", dtype=str, keep_default_na=False)


def clave_texto(serie: pd.Series) -> pd.Series:
    """Versión comparable de un texto: sin mayúsculas, tildes, puntos ni espacios de más."""
    return (
        serie.fillna("").astype(str)
        .str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii")
        .str.lower()
        .str.replace(".", "", regex=False)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )


def parsear_fechas(serie: pd.Series, formatos=c.FORMATOS_FECHA) -> pd.Series:
    """Prueba cada formato en orden; lo que no encaja en ninguno queda como NaT."""
    fechas = pd.Series(pd.NaT, index=serie.index, dtype="datetime64[ns]")
    for formato in formatos:
        fechas = fechas.fillna(pd.to_datetime(serie, format=formato, errors="coerce"))
    return fechas


# --- Reglas --------------------------------------------------------------
def recortar_espacios(df: pd.DataFrame) -> pd.DataFrame:
    """Quita espacios en los extremos y pasa los vacíos a nulo."""
    texto = df.select_dtypes("object").columns
    return df.assign(**{col: df[col].str.strip().replace("", pd.NA) for col in texto})


def eliminar_duplicados(df: pd.DataFrame, clave: str = "id_reclamo") -> pd.DataFrame:
    """Descarta filas idénticas. Si un id se repite con datos distintos, avisa en vez de elegir."""
    unico = df.drop_duplicates()
    conflictos = unico.loc[unico[clave].duplicated(), clave].tolist()
    if conflictos:
        raise ValueError(f"{clave} repetido con datos distintos: {conflictos}")
    return unico.reset_index(drop=True)


def normalizar_fechas(df: pd.DataFrame, columna: str = "fecha_registro") -> pd.DataFrame:
    return df.assign(**{columna: parsear_fechas(df[columna])})


def normalizar_categoria(df: pd.DataFrame, columna: str, catalogo: dict[str, list[str]]) -> pd.DataFrame:
    """Unifica sinónimos. Un valor desconocido frena el proceso: no se pierde en silencio."""
    sinonimos = {variante: canonico for canonico, variantes in catalogo.items() for variante in variantes}
    normalizada = clave_texto(df[columna]).map(sinonimos)
    desconocidos = df.loc[normalizada.isna() & df[columna].notna(), columna].unique().tolist()
    if desconocidos:
        raise ValueError(f"Valores de '{columna}' fuera de catálogo: {desconocidos}")
    return df.assign(**{columna: normalizada})


def completar_zona(df: pd.DataFrame) -> pd.DataFrame:
    """Completa la zona vacía con la del mismo cliente, solo si ese cliente tiene una única zona."""
    zonas = df.dropna(subset=["zona"]).groupby("id_cliente")["zona"].agg(["nunique", "first"])
    zona_cliente = zonas.loc[zonas["nunique"] == 1, "first"]
    completa = df["zona"].fillna(df["id_cliente"].map(zona_cliente))
    return df.assign(
        zona=completa.fillna(c.SIN_ZONA),
        zona_inferida=df["zona"].isna() & completa.notna(),
    )


def corregir_montos(df: pd.DataFrame, columna: str = "monto_pedido_ars") -> pd.DataFrame:
    """Negativos a valor absoluto (con marca). Los faltantes quedan nulos: no se inventan montos."""
    monto = pd.to_numeric(df[columna])
    return df.assign(**{columna: monto.abs(), "monto_corregido_signo": monto < 0})


def marcar_sin_comentario(df: pd.DataFrame, columna: str = "comentario_cliente") -> pd.DataFrame:
    """Marca vacíos, 'N/A' y 'Sin comentarios.' para no mandarlos a Gemini."""
    vacio = clave_texto(df[columna]).isin(["", *c.TEXTOS_SIN_COMENTARIO])
    return df.assign(**{columna: df[columna].mask(vacio), "sin_comentario": vacio})


# --- Secuencia completa --------------------------------------------------
def limpiar(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.pipe(recortar_espacios)
        .pipe(eliminar_duplicados)
        .pipe(normalizar_fechas)
        .pipe(normalizar_categoria, "canal", c.CANALES)
        .pipe(normalizar_categoria, "zona", c.ZONAS)
        .pipe(completar_zona)
        .pipe(corregir_montos)
        .pipe(marcar_sin_comentario)
    )
