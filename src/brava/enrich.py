"""Clasificación de comentarios con Gemini (API REST, salida JSON con valores cerrados).

Solo se clasifican los comentarios ÚNICOS y el resultado se cruza con el dataset.
Cada respuesta se guarda en disco: volver a correr no consume cuota.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pandas as pd
import requests

from brava import constants as c

URL = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"

OPCIONES = {
    "categoria_reclamo": c.CATEGORIAS,
    "sentimiento": c.SENTIMIENTOS,
    "urgencia": c.URGENCIAS,
    "venta_afectada": c.VENTA_AFECTADA,
}
INTRODUCCION = """Sos analista de atención al cliente de Cervecería Brava (cerveza artesanal, Argentina).
Clasificá el comentario de un cliente (bar, distribuidor o retail)."""
DEFINICIONES = {
    "categoria_reclamo": """categoria_reclamo:
- Logística/Entrega: demoras, entregas incompletas, mercadería golpeada, fletes, horarios.
- Calidad de Producto: sabor, gas, envases defectuosos, vencimientos próximos.
- Facturación: montos, remitos, notas de crédito, cobros.
- Quiebre de Stock: faltantes, pedidos recortados, cupos por falta de disponibilidad.
- Consulta/Sin Reclamo: consultas, elogios, comentarios vacíos o sin problema.""",
    "sentimiento": "sentimiento: Positivo, Neutro o Negativo.",
    "urgencia": """urgencia: Alta (pérdida de venta inmediata, producto inutilizable, riesgo sanitario o de relación comercial),
Media (afecta la operación pero hay margen), Baja (consulta, elogio o tema administrativo sin impacto inmediato).""",
    "venta_afectada": """venta_afectada:
- Sí: el comentario dice expresamente que perdió ventas o no pudo vender. Por ejemplo, se quedó sin producto para vender,
  lo rechazó, lo desconectó, se lo devolvieron sus clientes o dice que es imposible venderlo.
- No: cualquier otro caso, aunque el problema sea grave o parezca probable que haya perdido ventas.
  Recibir menos cantidad o producto dañado no alcanza si no menciona el efecto en sus ventas. No supongas.""",
}


def armar_prompt(texto: str, campos=tuple(OPCIONES)) -> str:
    definiciones = "\n".join(DEFINICIONES[campo] for campo in campos)
    return f"{INTRODUCCION}\n\n{definiciones}\n\nComentario: {texto}"


def armar_esquema(campos) -> dict:
    """Obliga a Gemini a responder solo los campos pedidos y con valores permitidos."""
    return {
        "type": "OBJECT",
        "properties": {campo: {"type": "STRING", "enum": OPCIONES[campo]} for campo in campos},
        "required": list(campos),
    }


RESPUESTA_SIN_COMENTARIO = {"categoria_reclamo": c.SIN_RECLAMO, "sentimiento": "Neutro", "urgencia": "Baja",
                            "venta_afectada": "No"}


def leer_cache(ruta: str | Path) -> dict[str, dict]:
    ruta = Path(ruta)
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def guardar_cache(cache: dict[str, dict], ruta: str | Path) -> None:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")


def llamar_gemini(texto: str, campos: list[str], api_key: str, modelo: str, intentos: int = 6) -> dict:
    """Una llamada, con reintentos ante límite de cuota, caída del servicio o timeout."""
    cuerpo = {
        "contents": [{"parts": [{"text": armar_prompt(texto, campos)}]}],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
            "responseSchema": armar_esquema(campos),
        },
    }
    for intento in range(intentos):
        try:
            r = requests.post(URL.format(modelo=modelo), json=cuerpo,
                              headers={"x-goog-api-key": api_key}, timeout=120)
        except (requests.Timeout, requests.ConnectionError):
            r = None
        if r is None or r.status_code in (429, 500, 503):
            time.sleep(min(2 ** (intento + 1), 60))
            continue
        r.raise_for_status()
        return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
    raise RuntimeError(f"Gemini no respondió tras {intentos} intentos")


def clasificar_textos(textos, ruta_cache: str | Path = c.CACHE_GEMINI, pausa: float = 1.0) -> dict[str, dict]:
    """Pide a Gemini solo lo que falte en el caché: textos nuevos o columnas nuevas.

    Así, agregar una columna no modifica las clasificaciones que ya estaban.
    """
    cache = leer_cache(ruta_cache)
    for texto in textos:
        faltan = [campo for campo in OPCIONES if campo not in cache.get(texto, {})]
        if not faltan:
            continue
        modelo = os.environ.get("GEMINI_MODEL") or c.MODELO_GEMINI
        respuesta = llamar_gemini(texto, faltan, os.environ["GEMINI_API_KEY"], modelo)
        cache[texto] = cache.get(texto, {}) | respuesta
        guardar_cache(cache, ruta_cache)
        time.sleep(pausa)  # límite por minuto del tier gratuito
    return cache


def enriquecer(df: pd.DataFrame, ruta_cache: str | Path = c.CACHE_GEMINI) -> pd.DataFrame:
    """Agrega las columnas de OPCIONES. Requiere la columna sin_comentario."""
    textos = df.loc[~df["sin_comentario"], "comentario_cliente"]
    clasificacion = clasificar_textos(textos.unique(), ruta_cache)
    respuestas = [
        RESPUESTA_SIN_COMENTARIO if vacio else clasificacion[texto]
        for texto, vacio in zip(df["comentario_cliente"], df["sin_comentario"])
    ]
    return df.join(pd.DataFrame(respuestas, index=df.index)[list(OPCIONES)])
