import pandas as pd

from brava import bigquery


def test_a_registros_convierte_fechas_y_vacios():
    fila = {col: "x" for col in bigquery.COLUMNAS} | {
        "fecha_registro": pd.Timestamp("2026-10-07"), "monto_pedido_ars": float("nan"),
        "comentario_cliente": None, "sin_comentario": True,
    }
    registro = bigquery.a_registros(pd.DataFrame([fila]))[0]
    assert list(registro) == list(bigquery.COLUMNAS)
    assert registro["fecha_registro"] == "2026-10-07"
    assert registro["monto_pedido_ars"] is None and registro["comentario_cliente"] is None
    assert registro["sin_comentario"] is True
