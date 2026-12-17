"""Carga del dataset final en BigQuery, con una vista lista para Looker Studio."""
from __future__ import annotations

import pandas as pd
from google.cloud import bigquery

from brava import constants as c
from brava.acceso import credenciales

DATASET, TABLA, VISTA = "cerveceria_brava", "reclamos", "reclamos_tablero"
UBICACION = "US"

COLUMNAS = {  # nombre: (tipo, descripción)
    "id_reclamo": ("STRING", "Identificador único del reclamo"),
    "fecha_registro": ("DATE", "Fecha en que se registró"),
    "id_cliente": ("STRING", "Identificador del cliente"),
    "nombre_cliente": ("STRING", "Nombre del cliente"),
    "canal": ("STRING", "Canal de venta, unificado"),
    "zona": ("STRING", "Zona geográfica, unificada"),
    "producto": ("STRING", "Producto del pedido"),
    "monto_pedido_ars": ("FLOAT64", "Monto del pedido en pesos. Vacío si no se informó"),
    "comentario_cliente": ("STRING", "Comentario original. Vacío si no tenía contenido"),
    "zona_inferida": ("BOOL", "La zona estaba vacía y se completó con la del mismo cliente"),
    "monto_corregido_signo": ("BOOL", "El monto era negativo y se pasó a positivo"),
    "sin_comentario": ("BOOL", "No había texto para clasificar"),
    "categoria_reclamo": ("STRING", "Motivo del contacto, clasificado por Gemini"),
    "sentimiento": ("STRING", "Positivo, Neutro o Negativo, clasificado por Gemini"),
    "urgencia": ("STRING", "Alta, Media o Baja, clasificada por Gemini"),
    "venta_afectada": ("STRING", "Sí, si el cliente dice que perdió ventas o no pudo vender. Clasificada por Gemini"),
}

SQL_VISTA = """
CREATE OR REPLACE VIEW `{base}.{vista}`
OPTIONS (description = "Fuente del tablero: solo reclamos, sin consultas ni elogios") AS
SELECT
  id_reclamo, fecha_registro, nombre_cliente, canal, zona, producto,
  categoria_reclamo, sentimiento, urgencia, venta_afectada, comentario_cliente,
  monto_pedido_ars AS monto_con_reclamo,
  IF(venta_afectada = "Sí", monto_pedido_ars, 0) AS monto_venta_afectada,
  IF(urgencia = "Alta", 1, 0) AS es_urgente
FROM `{base}.{tabla}`
WHERE categoria_reclamo != "{sin_reclamo}"
"""

SQL_CONTROL = """
SELECT COUNT(*) AS reclamos, SUM(monto_con_reclamo) AS monto, SUM(monto_venta_afectada) AS monto_venta_afectada
FROM `{base}.{vista}`
"""


def a_registros(df: pd.DataFrame) -> list[dict]:
    """Pasa la tabla al formato de carga: fechas como texto y vacíos como nulos."""
    tabla = df[list(COLUMNAS)].assign(fecha_registro=df["fecha_registro"].dt.strftime("%Y-%m-%d"))
    return tabla.astype(object).where(tabla.notna(), None).to_dict("records")


def publicar(df: pd.DataFrame, proyecto: str) -> dict:
    """Reemplaza la tabla, actualiza la vista y devuelve sus totales para controlarlos."""
    cliente = bigquery.Client(project=proyecto, credentials=credenciales(proyecto), location=UBICACION)
    base = f"{proyecto}.{DATASET}"

    cliente.create_dataset(DATASET, exists_ok=True)
    esquema = [bigquery.SchemaField(n, tipo, description=texto) for n, (tipo, texto) in COLUMNAS.items()]
    configuracion = bigquery.LoadJobConfig(schema=esquema, write_disposition="WRITE_TRUNCATE")
    cliente.load_table_from_json(a_registros(df), f"{base}.{TABLA}", job_config=configuracion).result()

    nombres = {"base": base, "tabla": TABLA, "vista": VISTA, "sin_reclamo": c.SIN_RECLAMO}
    cliente.query(SQL_VISTA.format(**nombres)).result()
    return dict(next(iter(cliente.query(SQL_CONTROL.format(**nombres)).result())))
