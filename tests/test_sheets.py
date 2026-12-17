import pandas as pd
import pytest

from brava import constants as c, sheets


@pytest.fixture
def df():
    base = {"fecha_registro": pd.Timestamp("2026-11-05"), "id_cliente": "CLI-001", "nombre_cliente": "Bar",
            "canal": "Distribuidor", "zona": "CABA", "producto": c.PRODUCTOS[0], "comentario_cliente": "x",
            "zona_inferida": False, "monto_corregido_signo": False, "sin_comentario": False,
            "sentimiento": "Negativo", "urgencia": "Alta", "venta_afectada": "Sí"}
    return pd.DataFrame([
        base | {"id_reclamo": "REC-1", "monto_pedido_ars": 10.5, "categoria_reclamo": "Facturación"},
        base | {"id_reclamo": "REC-2", "monto_pedido_ars": None, "categoria_reclamo": c.SIN_RECLAMO},
    ])


def test_preparar_marca_reclamos_y_mes(df):
    tabla = sheets.preparar(df)
    assert tabla["Es reclamo"].tolist() == ["Sí", "No"]
    assert tabla["Mes"].tolist() == ["2026-11", "2026-11"]


def test_celda_respeta_tipos():
    assert sheets.celda(None) == {}  # un monto vacío no pasa a ser cero
    assert sheets.celda(pd.Timestamp("1900-01-01")) == {"userEnteredValue": {"numberValue": 2}}
    assert sheets.celda("=A1") == {"userEnteredValue": {"formulaValue": "=A1"}}


def test_no_borra_pestanas_ajenas(df):
    pedidos = sheets.armar_pedidos(df, {7: "Datos", 8: "Notas del equipo"})
    borradas = [p["deleteSheet"]["sheetId"] for p in pedidos if "deleteSheet" in p]
    assert borradas == [7, sheets.TEMPORAL]
