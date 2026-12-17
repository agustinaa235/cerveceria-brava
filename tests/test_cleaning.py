import pandas as pd
import pytest

from brava import cleaning as cl
from brava import constants as c


def test_parsear_fechas_tres_formatos_y_invalida():
    out = cl.parsear_fechas(pd.Series(["2026-10-07", "11/09/2026", "23-09-26", "ayer"]))
    assert out[:3].tolist() == [pd.Timestamp("2026-10-07"), pd.Timestamp("2026-09-11"), pd.Timestamp("2026-09-23")]
    assert pd.isna(out[3])


def test_normalizar_categoria_unifica_variantes():
    df = pd.DataFrame({"zona": ["C.A.B.A.", " amba  OESTE", "Interior País", None]})
    out = cl.normalizar_categoria(df, "zona", c.ZONAS)["zona"]
    assert out[:3].tolist() == ["CABA", "AMBA Oeste", "Interior"] and pd.isna(out[3])


def test_normalizar_categoria_avisa_valor_desconocido():
    with pytest.raises(ValueError, match="Uruguay"):
        cl.normalizar_categoria(pd.DataFrame({"zona": ["Uruguay"]}), "zona", c.ZONAS)


def test_eliminar_duplicados():
    df = pd.DataFrame({"id_reclamo": ["R1", "R1", "R2"], "x": [1, 1, 2]})
    assert len(cl.eliminar_duplicados(df)) == 2
    with pytest.raises(ValueError, match="R1"):
        cl.eliminar_duplicados(df.assign(x=[1, 9, 2]))


def test_completar_zona_solo_si_el_cliente_tiene_una():
    df = pd.DataFrame({"id_cliente": ["A", "A", "B", "B", "B"], "zona": ["CABA", None, "CABA", "Interior", None]})
    out = cl.completar_zona(df)
    assert out["zona"].tolist() == ["CABA", "CABA", "CABA", "Interior", c.SIN_ZONA]
    assert out["zona_inferida"].tolist() == [False, True, False, False, False]


def test_corregir_montos():
    out = cl.corregir_montos(pd.DataFrame({"monto_pedido_ars": ["100", "-50", None]}))
    assert out["monto_pedido_ars"][:2].tolist() == [100, 50] and pd.isna(out["monto_pedido_ars"][2])
    assert out["monto_corregido_signo"].tolist() == [False, True, False]


def test_marcar_sin_comentario():
    out = cl.marcar_sin_comentario(pd.DataFrame({"comentario_cliente": ["N/A", None, "Sin comentarios.", "Llegó tarde"]}))
    assert out["sin_comentario"].tolist() == [True, True, True, False]


def test_las_reglas_no_modifican_la_entrada():
    df = pd.DataFrame({"monto_pedido_ars": ["-50"]})
    cl.corregir_montos(df)
    assert df["monto_pedido_ars"].tolist() == ["-50"]
