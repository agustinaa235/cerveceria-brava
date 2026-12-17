"""Control de calidad: diagnóstico del crudo y contrato que debe cumplir el dataset limpio."""
from __future__ import annotations

import pandas as pd
import pandera.pandas as pa

from brava import constants as c
from brava.cleaning import clave_texto

ESQUEMA_LIMPIO = pa.DataFrameSchema(
    {
        "id_reclamo": pa.Column(str, pa.Check.str_matches(r"^REC-\d+$"), unique=True),
        "fecha_registro": pa.Column("datetime64[ns]"),
        "id_cliente": pa.Column(str, pa.Check.str_matches(r"^CLI-\d+$")),
        "canal": pa.Column(str, pa.Check.isin(list(c.CANALES))),
        "zona": pa.Column(str, pa.Check.isin([*c.ZONAS, c.SIN_ZONA])),
        "producto": pa.Column(str, pa.Check.isin(c.PRODUCTOS)),
        "monto_pedido_ars": pa.Column(float, pa.Check.gt(0), nullable=True),
    }
)

ESQUEMA_ENRIQUECIDO = ESQUEMA_LIMPIO.add_columns(
    {
        "categoria_reclamo": pa.Column(str, pa.Check.isin(c.CATEGORIAS)),
        "sentimiento": pa.Column(str, pa.Check.isin(c.SENTIMIENTOS)),
        "urgencia": pa.Column(str, pa.Check.isin(c.URGENCIAS)),
        "venta_afectada": pa.Column(str, pa.Check.isin(c.VENTA_AFECTADA)),
    }
)


def validar(df: pd.DataFrame, esquema: pa.DataFrameSchema = ESQUEMA_LIMPIO) -> pd.DataFrame:
    """Devuelve el mismo DataFrame, o falla listando todos los incumplimientos juntos."""
    return esquema.validate(df, lazy=True)


def diagnosticar(crudo: pd.DataFrame) -> pd.Series:
    """Cuenta filas afectadas por cada problema en el archivo crudo (antes de limpiar)."""
    fecha_iso = pd.to_datetime(crudo["fecha_registro"], format="%Y-%m-%d", errors="coerce")
    monto = pd.to_numeric(crudo["monto_pedido_ars"], errors="coerce")
    return pd.Series(
        {
            "Filas duplicadas": crudo.duplicated().sum(),
            "Fechas en formato no ISO": fecha_iso.isna().sum(),
            "Canal con escritura no estándar": (~crudo["canal"].isin(c.CANALES)).sum(),
            "Zona con escritura no estándar": (~crudo["zona"].isin([*c.ZONAS, ""])).sum(),
            "Zona vacía": crudo["zona"].str.strip().eq("").sum(),
            "Monto vacío": monto.isna().sum(),
            "Monto negativo": (monto < 0).sum(),
            "Comentario vacío o sin contenido": clave_texto(crudo["comentario_cliente"])
            .isin(["", *c.TEXTOS_SIN_COMENTARIO]).sum(),
            "Producto fuera de catálogo": (~crudo["producto"].str.strip().isin(c.PRODUCTOS)).sum(),
            "Cliente con más de un nombre": (
                crudo.groupby("id_cliente")["nombre_cliente"].transform("nunique") > 1
            ).sum(),
        },
        name="filas_afectadas",
    )


def producto_no_coincide(df: pd.DataFrame) -> pd.Series:
    """True si el comentario nombra un producto distinto al de la columna `producto`."""
    nombres = ["Honey", "IPA", "Golden", "Lager", "Porter"]
    patron = rf"\b({'|'.join(nombres)})\b"
    mencionado = df["comentario_cliente"].str.extract(patron, expand=False)
    pedido = df["producto"].str.extract(patron, expand=False)
    return mencionado.notna() & (mencionado != pedido)
