"""Agregaciones reutilizables para el notebook, Sheets y Looker Studio."""
from __future__ import annotations

import pandas as pd

from brava import constants as c


def solo_reclamos(df: pd.DataFrame) -> pd.DataFrame:
    """Excluye consultas, elogios y filas sin comentario."""
    return df[df["categoria_reclamo"] != c.SIN_RECLAMO]


def resumir(df: pd.DataFrame, por: str | list[str]) -> pd.DataFrame:
    """Reclamos, monto, ticket promedio y participación, de mayor a menor monto."""
    tabla = df.groupby(por).agg(
        reclamos=("id_reclamo", "size"),
        monto=("monto_pedido_ars", "sum"),
        ticket_promedio=("monto_pedido_ars", "mean"),
    )
    tabla["pct_reclamos"] = tabla["reclamos"] / tabla["reclamos"].sum()
    tabla["pct_monto"] = tabla["monto"] / tabla["monto"].sum()
    return tabla.sort_values("monto", ascending=False)


def matriz(df: pd.DataFrame, filas: str, columnas: str, valor: str | None = None) -> pd.DataFrame:
    """Tabla cruzada: cantidad de reclamos, o suma de `valor` si se indica."""
    if valor is None:
        return pd.crosstab(df[filas], df[columnas])
    return df.pivot_table(index=filas, columns=columnas, values=valor, aggfunc="sum", fill_value=0)


def por_semana(df: pd.DataFrame, columna: str = "categoria_reclamo") -> pd.DataFrame:
    """Reclamos por semana (identificada por su lunes) y valor de `columna`."""
    semana = df["fecha_registro"].dt.to_period("W-SUN").dt.start_time.rename("semana")
    return pd.crosstab(semana, df[columna])
