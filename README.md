# Cervecería Brava: análisis de reclamos

Prueba de concepto que limpia los reclamos de clientes, clasifica los comentarios con Gemini e identifica dónde está el mayor riesgo económico.

## Resultados principales

Período: septiembre a noviembre de 2026. Son 373 reclamos sobre pedidos por $296,6 M.

1. **Reparto en AMBA Oeste:** reúne 101 de los 120 reclamos de entrega. Es el foco principal y la acción prioritaria.
2. **Honey en barril:** los reclamos por calidad pasaron de 14 entre septiembre y octubre a 70 en noviembre, en todas las zonas.
3. **Golden en lata:** 55 reclamos por falta de stock en CABA y AMBA Norte.

El análisis completo está en [notebooks/analisis_reclamos.ipynb](notebooks/analisis_reclamos.ipynb) y se puede leer sin ejecutar nada.

## Tablero

[Ver el tablero en Looker Studio](https://datastudio.google.com/reporting/37f95f4a-63ff-4c3f-91d5-4607699f8efa/page/r3jFG): una sola página para el Director Comercial, con el foco de los reclamos, el monto en riesgo por zona, canal y producto, y la acción prioritaria. Se alimenta de la vista `reclamos_tablero` de BigQuery.

## Análisis complementario

[Ver el análisis complementario en Google Sheets](https://docs.google.com/spreadsheets/d/1At6yWWn6H8r-OHQ_v0ikbfn4TAy6qIXLfiJ1lO7ZeSA/edit?gid=102#gid=102): las tablas de resumen en una hoja de cálculo.

## Estructura

```
├── data/
│   ├── raw/          Archivo original, no se modifica
│   ├── interim/      Respuestas de Gemini guardadas
│   └── processed/    Dataset final limpio y enriquecido
├── docs/             Decisiones tomadas y su porqué
├── notebooks/        Exploración, limpieza y análisis
├── src/brava/
│   ├── constants.py  Rutas, catálogos y colores de marca
│   ├── cleaning.py   Reglas de limpieza, una función por regla
│   ├── validation.py Controles de calidad
│   ├── enrich.py     Clasificación con Gemini
│   ├── analysis.py   Tablas de resumen
│   ├── charts.py     Gráficos
│   ├── pipeline.py   Proceso completo
│   ├── acceso.py     Inicio de sesión en Google
│   └── bigquery.py   Carga en BigQuery
└── tests/            Pruebas automáticas
```

## Cómo ejecutarlo

Requiere Python 3.11 o superior. En Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -e .
copy .env.example .env
```

Completar `GEMINI_API_KEY` en `.env` con una clave de [Google AI Studio](https://aistudio.google.com/apikey). Solo hace falta si hay comentarios nuevos: los actuales ya están clasificados en `data/interim/`.

```powershell
python -m brava.pipeline   # genera el dataset final
pytest                     # corre las pruebas
jupyter notebook           # abre el análisis
```

### Ejecutar el notebook en VS Code

1. Abrir `notebooks/analisis_reclamos.ipynb`.
2. Arriba a la derecha, elegir el kernel: *Select Kernel → Python Environments → `.venv`*. También funciona con otro Python 3.11 o superior, porque la primera celda instala las librerías.
3. Tocar *Restart* y después *Run All*.

## Cargar en BigQuery (opcional)

La última sección del notebook carga los resultados en BigQuery. Sin esta configuración, ese paso se omite y el resto funciona igual.

1. Instalar [gcloud](https://cloud.google.com/sdk/docs/install) e iniciar sesión con `gcloud auth login`.
2. Completar `GCP_PROJECT_ID` en `.env` con el identificador del proyecto.
3. Ejecutar el notebook completo.

Quedan la tabla `reclamos`, con todo el dataset, y la vista `reclamos_tablero`, que usa Looker Studio. Si se usa más de una cuenta de Google, indicar el perfil de gcloud en `GCLOUD_PERFIL`.

## Dataset final

`data/processed/reclamos_enriquecidos.csv` tiene 400 filas, una por reclamo o comentario. A las columnas originales se agregan:

- **`categoria_reclamo`:** Logística/Entrega, Calidad de Producto, Facturación, Quiebre de Stock o Consulta/Sin Reclamo.
- **`sentimiento`:** Positivo, Neutro o Negativo.
- **`urgencia`:** Alta, Media o Baja.
- **`venta_afectada`:** Sí, cuando el cliente dice que perdió ventas o no pudo vender el producto.
- **`zona_inferida`:** la zona estaba vacía y se completó con la del mismo cliente.
- **`monto_corregido_signo`:** el monto era negativo y se pasó a positivo.
- **`sin_comentario`:** no había texto para clasificar.

Los criterios de limpieza y el porqué de cada columna están en [docs/decisiones.md](docs/decisiones.md).
