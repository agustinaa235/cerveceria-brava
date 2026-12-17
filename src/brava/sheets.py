"""Publica el dataset final en Google Sheets para el equipo Comercial.

Uso: python -m brava.sheets               crea la hoja, o la actualiza si GOOGLE_SHEET_ID está en .env
     python -m brava.sheets --compartir   además, la abre a cualquiera con el enlace, solo lectura

Todo viaja en un único pedido a la API: si algo falla, la hoja queda como estaba.
"""
from __future__ import annotations

import argparse
import os

import gspread
import pandas as pd
from dotenv import load_dotenv

from brava import constants as c
from brava.analysis import resumir, solo_reclamos

TITULO = "Cervecería Brava: tablero de reclamos"
CREDENCIALES = c.RAIZ / "google_credentials.json"  # cliente OAuth descargado de Google Cloud
SESION = c.RAIZ / "google_credentials_sesion.json"  # se crea sola en el primer ingreso
PERMISOS = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.file",  # solo archivos creados por este script
]

RESUMEN, ANALISIS, DATOS, TEMPORAL = 101, 102, 103, 104  # identificadores de pestaña
PESTANAS = {RESUMEN: "Resumen", ANALISIS: "Análisis", DATOS: "Datos"}

COLUMNAS = {
    "id_reclamo": "Reclamo", "fecha_registro": "Fecha", "mes": "Mes", "id_cliente": "Código cliente",
    "nombre_cliente": "Cliente", "canal": "Canal", "zona": "Zona", "producto": "Producto",
    "monto_pedido_ars": "Monto del pedido", "categoria_reclamo": "Categoría", "sentimiento": "Sentimiento",
    "urgencia": "Urgencia", "venta_afectada": "Venta afectada", "es_reclamo": "Es reclamo",
    "comentario_cliente": "Comentario", "zona_inferida": "Zona completada",
    "monto_corregido_signo": "Monto corregido", "sin_comentario": "Sin comentario",
}
FILTROS = ["Zona", "Categoría", "Canal", "Producto", "Mes", "Urgencia"]

PESOS, ENTERO, PORCENTAJE = "$#,##0", "#,##0", "0.0%"
COLORES_CATEGORIA = [c.NEGRO_MALTA, "#C4BFBA", c.AMBAR, "#8C857F"]  # Calidad, Facturación, Logística, Quiebre
FILA_TABLAS = 8  # fila (desde 0) donde empieza la tabla dinámica en Análisis
FILA_MATRIZ = 28
COL_MATRIZ = 5


# --- Utilidades ----------------------------------------------------------
def preparar(df: pd.DataFrame) -> pd.DataFrame:
    """Ordena y renombra las columnas, y agrega el mes y la marca de reclamo."""
    tabla = df.assign(
        mes=df["fecha_registro"].dt.strftime("%Y-%m"),
        es_reclamo=df["categoria_reclamo"] != c.SIN_RECLAMO,
    )[list(COLUMNAS)].rename(columns=COLUMNAS)
    logicas = tabla.select_dtypes("bool").columns
    return tabla.assign(**{col: tabla[col].map({True: "Sí", False: "No"}) for col in logicas})


def celda(valor) -> dict:
    """Convierte un valor de Python en una celda; lo que empieza con '=' es fórmula."""
    if pd.isna(valor):
        return {}
    if isinstance(valor, pd.Timestamp):  # Sheets cuenta los días desde el 30/12/1899
        tipo, valor = "numberValue", (valor - pd.Timestamp("1899-12-30")).days
    elif isinstance(valor, str):
        tipo = "formulaValue" if valor.startswith("=") else "stringValue"
    else:
        tipo, valor = "numberValue", float(valor)
    return {"userEnteredValue": {tipo: valor}}


def color(hexa: str) -> dict:
    partes = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return {"rgbColor": dict(zip(("red", "green", "blue"), partes))}


def rango(hoja: int, fila: int, hasta_fila: int, col: int, hasta_col: int) -> dict:
    """Rango desde 0, sin incluir los extremos finales."""
    return {"sheetId": hoja, "startRowIndex": fila, "endRowIndex": hasta_fila,
            "startColumnIndex": col, "endColumnIndex": hasta_col}


def punto(hoja: int, fila: int, col: int) -> dict:
    return {"sheetId": hoja, "rowIndex": fila, "columnIndex": col}


def escribir(hoja: int, filas: list[list], fila: int = 0, col: int = 0) -> dict:
    return {"updateCells": {
        "start": punto(hoja, fila, col),
        "rows": [{"values": [celda(v) for v in valores]} for valores in filas],
        "fields": "userEnteredValue",
    }}


def formato(donde: dict, numero: str | None = None, fondo: str | None = None, letra: str | None = None,
            negrita: bool | None = None, tamano: int | None = None, tipo: str = "NUMBER") -> dict:
    estilo, campos = {}, []
    if numero:
        estilo["numberFormat"] = {"type": tipo, "pattern": numero}
        campos.append("numberFormat")
    if fondo:
        estilo["backgroundColorStyle"] = color(fondo)
        campos.append("backgroundColorStyle")
    texto = {"foregroundColorStyle": color(letra) if letra else None, "bold": negrita, "fontSize": tamano}
    texto = {clave: valor for clave, valor in texto.items() if valor is not None}
    if texto:
        estilo["textFormat"] = texto
        campos += [f"textFormat.{clave}" for clave in texto]
    return {"repeatCell": {"range": donde, "cell": {"userEnteredFormat": estilo},
                           "fields": ",".join(f"userEnteredFormat.{campo}" for campo in campos)}}


def encabezado(donde: dict) -> dict:
    return formato(donde, fondo=c.NEGRO_MALTA, letra="#FFFFFF", negrita=True)


def anchos(hoja: int, pixeles: list[int]) -> list[dict]:
    return [{"updateDimensionProperties": {
        "range": {"sheetId": hoja, "dimension": "COLUMNS", "startIndex": i, "endIndex": i + 1},
        "properties": {"pixelSize": ancho}, "fields": "pixelSize"}} for i, ancho in enumerate(pixeles)]


# --- Pestañas ------------------------------------------------------------
def recrear_pestanas(existentes: dict[int, str], filas_datos: int) -> list[dict]:
    """Reemplaza solo las pestañas de este script (y la vacía inicial); las demás no se tocan."""
    borrar = [i for i, nombre in existentes.items() if nombre in PESTANAS.values() or i == 0]
    tamanos = {RESUMEN: (60, 7), ANALISIS: (60, 10), DATOS: (filas_datos, len(COLUMNAS))}
    nuevas = [{"addSheet": {"properties": {
        "sheetId": i, "title": nombre, "index": orden,
        "gridProperties": {"rowCount": tamanos[i][0], "columnCount": tamanos[i][1],
                           "hideGridlines": i != DATOS, "frozenRowCount": 1 if i == DATOS else 0},
    }}} for orden, (i, nombre) in enumerate(PESTANAS.items())]
    # La temporal existe porque Sheets no permite borrar la última pestaña.
    return [
        {"updateSpreadsheetProperties": {"properties": {"locale": "es_AR"}, "fields": "locale"}},
        {"addSheet": {"properties": {"sheetId": TEMPORAL, "title": "temporal"}}},
        *[{"deleteSheet": {"sheetId": i}} for i in borrar],
        *nuevas,
        {"deleteSheet": {"sheetId": TEMPORAL}},
    ]


def pestana_datos(tabla: pd.DataFrame) -> list[dict]:
    filas, columnas = len(tabla) + 1, list(tabla.columns)
    fecha, monto = columnas.index("Fecha"), columnas.index("Monto del pedido")
    ancho = {"Cliente": 200, "Producto": 280, "Canal": 180, "Comentario": 520, "Categoría": 160}
    return [
        escribir(DATOS, [columnas, *tabla.values.tolist()]),
        encabezado(rango(DATOS, 0, 1, 0, len(columnas))),
        formato(rango(DATOS, 1, filas, fecha, fecha + 1), "dd/mm/yyyy", tipo="DATE"),
        formato(rango(DATOS, 1, filas, monto, monto + 1), PESOS),
        {"setBasicFilter": {"filter": {"range": rango(DATOS, 0, filas, 0, len(columnas))}}},
        *anchos(DATOS, [ancho.get(col, 120) for col in columnas]),
    ]


def pestana_resumen(tabla: pd.DataFrame, zonas: list[str], categorias: list[str]) -> list[dict]:
    """Indicadores con fórmulas sobre Datos. El separador ';' funciona en cualquier configuración regional."""
    letra = {col: chr(65 + i) for i, col in enumerate(tabla.columns)}
    ref = {col: f"Datos!${x}:${x}" for col, x in letra.items()}
    es_reclamo = f'{ref["Es reclamo"]};"Sí"'
    monto = ref["Monto del pedido"]

    def contar(*extra: str) -> str:
        return f"COUNTIFS({';'.join([es_reclamo, *extra])})"

    def sumar(*extra: str) -> str:
        return f"SUMIFS({';'.join([monto, es_reclamo, *extra])})"

    afectada, alta = f'{ref["Venta afectada"]};"Sí"', f'{ref["Urgencia"]};"Alta"'
    filas = [
        ["Tablero de reclamos de Cervecería Brava"],
        ["Cubre todo el período y excluye consultas y elogios. Para filtrar, usar la pestaña Análisis."],
        [],
        ["Indicador", "Valor", "Qué mide"],
        ["Reclamos", f"={contar()}", "Cantidad de reclamos registrados"],
        ["Monto con reclamo", f"={sumar()}", "Valor de los pedidos con reclamo. Es exposición, no pérdida confirmada"],
        ["% de reclamos con venta afectada", f"={contar(afectada)}/B5", "El cliente perdió ventas o no pudo vender el producto"],
        ["Monto con venta afectada", f"={sumar(afectada)}", "Valor de los pedidos de esos reclamos"],
        ["% de reclamos de urgencia alta", f"={contar(alta)}/B5", "Porcentaje sobre el total de reclamos"],
        ["Reclamos sin monto", f'=B5-{contar(f"{monto};" + chr(34) + ">0" + chr(34))}',
         "Se cuentan como reclamo, pero no suman monto"],
    ]
    pedidos = [
        formato(rango(RESUMEN, 0, 1, 0, 1), negrita=True, tamano=16),
        formato(rango(RESUMEN, 1, 2, 0, 1), letra=c.PIZARRA),
        encabezado(rango(RESUMEN, 3, 4, 0, 3)),
        formato(rango(RESUMEN, 4, 10, 1, 2), ENTERO, negrita=True),
        formato(rango(RESUMEN, 4, 10, 2, 3), letra=c.PIZARRA),
        *[formato(rango(RESUMEN, f, f + 1, 1, 2), PESOS) for f in (5, 7)],
        *[formato(rango(RESUMEN, f, f + 1, 1, 2), PORCENTAJE) for f in (6, 8)],
    ]
    for dimension, valores in [("Zona", zonas), ("Categoría", categorias)]:
        filas.append([])
        inicio = len(filas)  # fila del encabezado, desde 0
        total = inicio + len(valores) + 2  # fila del total, como se ve en la hoja
        filas.append([dimension, "Reclamos", "Monto con reclamo", "% del monto", "Pedido promedio", "% con venta afectada"])
        for n, valor in enumerate(valores, start=inicio + 2):
            propio = f"{ref[dimension]};$A{n}"
            filas.append([valor, f"={contar(propio)}", f"={sumar(propio)}", f"=IF($C${total}=0;0;C{n}/$C${total})",
                          f"=IFERROR(AVERAGEIFS({monto};{es_reclamo};{propio});0)",
                          f"=IF(B{n}=0;0;{contar(propio, afectada)}/B{n})"])
        primera, ultima = inicio + 2, total - 1
        filas.append(["Total", f"=SUM(B{primera}:B{ultima})", f"=SUM(C{primera}:C{ultima})",
                      f"=SUM(D{primera}:D{ultima})", f"=AVERAGEIFS({monto};{es_reclamo})",
                      f"={contar(afectada)}/B{total}"])
        pedidos += [
            encabezado(rango(RESUMEN, inicio, inicio + 1, 0, 6)),
            formato(rango(RESUMEN, inicio + 1, total, 1, 2), ENTERO),
            formato(rango(RESUMEN, inicio + 1, total, 2, 3), PESOS),
            formato(rango(RESUMEN, inicio + 1, total, 3, 4), PORCENTAJE),
            formato(rango(RESUMEN, inicio + 1, total, 4, 5), PESOS),
            formato(rango(RESUMEN, inicio + 1, total, 5, 6), PORCENTAJE),
            formato(rango(RESUMEN, total - 1, total, 0, 6), fondo=c.CREMA, negrita=True),
        ]

    filas += [[], ["Los 10 clientes con mayor monto con reclamo"]]
    inicio = len(filas)
    cliente, reclamo, importe, marca = (letra[x] for x in ("Cliente", "Reclamo", "Monto del pedido", "Es reclamo"))
    filas.append([
        f'=QUERY(Datos!A:{chr(64 + len(letra))};"select {cliente}, count({reclamo}), sum({importe}) '
        f"where {marca} = 'Sí' group by {cliente} order by sum({importe}) desc limit 10 "
        f"label {cliente} 'Cliente', count({reclamo}) 'Reclamos', sum({importe}) 'Monto con reclamo'\";1)"
    ])
    pedidos += [
        formato(rango(RESUMEN, inicio - 1, inicio, 0, 1), negrita=True, tamano=12),
        encabezado(rango(RESUMEN, inicio, inicio + 1, 0, 3)),
        formato(rango(RESUMEN, inicio + 1, inicio + 11, 1, 2), ENTERO),
        formato(rango(RESUMEN, inicio + 1, inicio + 11, 2, 3), PESOS),
    ]
    return [escribir(RESUMEN, filas), *pedidos, *anchos(RESUMEN, [260, 130, 170, 110, 140, 160, 60])]


def tabla_dinamica(origen: dict, columnas: list[str], fila: int, col: int, filas: list[str],
                   valores: list[tuple[str, str, str]], en_columnas: list[str] = (), totales: bool = True) -> dict:
    """Tabla dinámica que solo cuenta reclamos. Las filas se ordenan de mayor a menor por el primer valor."""
    def grupo(nombre: str) -> dict:
        return {"sourceColumnOffset": columnas.index(nombre), "showTotals": totales, "sortOrder": "ASCENDING"}

    return {"updateCells": {
        "start": punto(ANALISIS, fila, col),
        "fields": "pivotTable",
        "rows": [{"values": [{"pivotTable": {
            "source": origen,
            "rows": [grupo(x) | {"sortOrder": "DESCENDING", "valueBucket": {"valuesIndex": 0}} for x in filas],
            "columns": [grupo(x) for x in en_columnas],
            "values": [{"sourceColumnOffset": columnas.index(x), "summarizeFunction": funcion, "name": nombre}
                       for x, funcion, nombre in valores],
            "filterSpecs": [{"columnOffsetIndex": columnas.index("Es reclamo"),
                             "filterCriteria": {"visibleValues": ["Sí"]}}],
        }}]}],
    }}


def grafico(zonas: int, categorias: int) -> dict:
    """Columnas apiladas sobre la matriz zona por categoría, así responde a los filtros."""
    inicio, fin = FILA_MATRIZ + 1, FILA_MATRIZ + 2 + zonas  # la primera fila de la matriz es un rótulo

    def serie(col: int) -> dict:
        return {"sourceRange": {"sources": [rango(ANALISIS, inicio, fin, col, col + 1)]}}

    return {"addChart": {"chart": {
        "spec": {
            "title": "Reclamos por zona y categoría",
            "basicChart": {
                "chartType": "COLUMN", "stackedType": "STACKED", "legendPosition": "TOP_LEGEND", "headerCount": 1,
                "domains": [{"domain": serie(COL_MATRIZ)}],
                "series": [{"series": serie(COL_MATRIZ + 1 + i), "targetAxis": "LEFT_AXIS",
                            "colorStyle": color(COLORES_CATEGORIA[i % len(COLORES_CATEGORIA)])}
                           for i in range(categorias)],
            },
        },
        "position": {"overlayPosition": {"anchorCell": punto(ANALISIS, FILA_TABLAS, COL_MATRIZ),
                                         "widthPixels": 680, "heightPixels": 370}},
    }}}


def segmentadores(origen: dict, columnas: list[str]) -> list[dict]:
    return [{"addSlicer": {"slicer": {
        "spec": {"dataRange": origen, "columnIndex": columnas.index(nombre), "filterCriteria": {},
                 "applyToPivotTables": True, "title": nombre, "backgroundColorStyle": color(c.CREMA)},
        "position": {"overlayPosition": {"anchorCell": punto(ANALISIS, 3, 0), "offsetXPixels": i * 205,
                                         "widthPixels": 195, "heightPixels": 45}},
    }}} for i, nombre in enumerate(FILTROS)]


def pestana_analisis(tabla: pd.DataFrame, zonas: int, categorias: int) -> list[dict]:
    columnas = list(tabla.columns)
    origen = rango(DATOS, 0, len(tabla) + 1, 0, len(columnas))
    cantidad, monto = ("Reclamo", "COUNTA", "Reclamos"), ("Monto del pedido", "SUM", "Monto con reclamo")
    return [
        escribir(ANALISIS, [["Reclamos y montos por zona y categoría"],
                            ["Los filtros modifican las dos tablas y el gráfico."]]),
        formato(rango(ANALISIS, 0, 1, 0, 1), negrita=True, tamano=16),
        formato(rango(ANALISIS, 1, 2, 0, 1), letra=c.PIZARRA),
        tabla_dinamica(origen, columnas, FILA_TABLAS, 0, ["Zona", "Categoría"], [cantidad, monto]),
        formato(rango(ANALISIS, FILA_TABLAS + 1, 60, 2, 3), ENTERO),
        formato(rango(ANALISIS, FILA_TABLAS + 1, 60, 3, 4), PESOS),
        tabla_dinamica(origen, columnas, FILA_MATRIZ, COL_MATRIZ, ["Zona"], [cantidad], ["Categoría"], totales=False),
        grafico(zonas, categorias),
        *segmentadores(origen, columnas),
        *anchos(ANALISIS, [170, 170, 100, 150, 40, 120, 140, 140, 140, 140]),
    ]


# --- Publicación ---------------------------------------------------------
def armar_pedidos(df: pd.DataFrame, existentes: dict[int, str]) -> list[dict]:
    """Todos los cambios a enviar, sin conectarse a Google."""
    tabla, reclamos = preparar(df), solo_reclamos(df)
    zonas = resumir(reclamos, "zona").index.tolist()
    categorias = resumir(reclamos, "categoria_reclamo").index.tolist()
    return [
        *recrear_pestanas(existentes, len(tabla) + 1),
        *pestana_datos(tabla),
        *pestana_resumen(tabla, zonas, categorias),
        *pestana_analisis(tabla, len(zonas), len(categorias)),
    ]


def publicar(compartir: bool = False) -> gspread.Spreadsheet:
    load_dotenv(c.RAIZ / ".env")
    if not CREDENCIALES.exists():
        raise SystemExit(f"Falta {CREDENCIALES.name}. Los pasos para obtenerlo están en el README.")
    df = pd.read_csv(c.CSV_FINAL, encoding="utf-8-sig", parse_dates=["fecha_registro"])
    cliente = gspread.oauth(scopes=PERMISOS, credentials_filename=str(CREDENCIALES),
                            authorized_user_filename=str(SESION))
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    libro = cliente.open_by_key(sheet_id) if sheet_id else cliente.create(TITULO)
    libro.batch_update({"requests": armar_pedidos(df, {h.id: h.title for h in libro.worksheets()})})
    if compartir:
        libro.share(None, perm_type="anyone", role="reader", with_link=True)
    return libro


if __name__ == "__main__":
    opciones = argparse.ArgumentParser(description="Publica el tablero de reclamos en Google Sheets")
    opciones.add_argument("--compartir", action="store_true", help="abre la hoja a cualquiera con el enlace (lectura)")
    libro = publicar(opciones.parse_args().compartir)
    print(f"Hoja lista: {libro.url}")
    if not os.environ.get("GOOGLE_SHEET_ID"):
        print(f"Para actualizar esta misma hoja la próxima vez, agregar a .env: GOOGLE_SHEET_ID={libro.id}")
