import pandas as pd

from brava import enrich


def test_enriquecer_clasifica_cada_texto_una_vez(tmp_path, monkeypatch):
    llamadas = []

    def falso(texto, *_):
        llamadas.append(texto)
        return {"categoria_reclamo": "Facturación", "sentimiento": "Negativo", "urgencia": "Media",
                "venta_afectada": "No"}

    monkeypatch.setattr(enrich, "llamar_gemini", falso)
    monkeypatch.setattr(enrich.time, "sleep", lambda _: None)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    df = pd.DataFrame({"comentario_cliente": ["a", "a", None], "sin_comentario": [False, False, True]})
    for _ in range(2):  # la segunda corrida sale del caché
        out = enrich.enriquecer(df, tmp_path / "cache.json")
    assert llamadas == ["a"]
    assert out["categoria_reclamo"].tolist() == ["Facturación", "Facturación", "Consulta/Sin Reclamo"]


def test_columna_nueva_no_cambia_lo_ya_clasificado(tmp_path, monkeypatch):
    anterior = {"categoria_reclamo": "Facturación", "sentimiento": "Negativo", "urgencia": "Alta"}
    enrich.guardar_cache({"a": anterior}, tmp_path / "cache.json")
    pedidos = []
    monkeypatch.setattr(enrich, "llamar_gemini", lambda texto, campos, *_: pedidos.append(campos) or {"venta_afectada": "No"})
    monkeypatch.setattr(enrich.time, "sleep", lambda _: None)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    cache = enrich.clasificar_textos(["a"], tmp_path / "cache.json")
    assert pedidos == [["venta_afectada"]]
    assert cache["a"] == anterior | {"venta_afectada": "No"}
