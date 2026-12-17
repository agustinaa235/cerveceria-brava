# Cervecería Brava: análisis de reclamos

Prueba de concepto que limpia los reclamos de clientes, clasifica los comentarios con Gemini e identifica dónde está el mayor riesgo económico.

## Resultados principales

Período: septiembre a noviembre de 2026. Son 373 reclamos sobre pedidos por $296,6 M.

1. **Reparto en AMBA Oeste:** reúne 101 de los 120 reclamos de entrega. Es el foco principal y la acción prioritaria.
2. **Honey en barril:** los reclamos por calidad pasaron de 14 entre septiembre y octubre a 70 en noviembre, en todas las zonas.
3. **Golden en lata:** 55 reclamos por falta de stock en CABA y AMBA Norte.

El análisis completo está en [notebooks/analisis_reclamos.ipynb](notebooks/analisis_reclamos.ipynb) y se puede leer sin ejecutar nada.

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
│   └── sheets.py     Tablero en Google Sheets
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

## Tablero en Google Sheets

`python -m brava.sheets` crea una hoja para que Comercial consulte los datos sin depender de nadie. Tiene tres pestañas:

- **Resumen:** indicadores con fórmulas (`COUNTIFS`, `SUMIFS`, `AVERAGEIFS` y `QUERY`), apertura por zona y por categoría, y los 10 clientes con mayor monto.
- **Análisis:** tabla dinámica con cantidad y monto por zona y categoría, un gráfico y seis filtros: zona, categoría, canal, producto, mes y urgencia.
- **Datos:** el dataset final, con filtro en cada columna.

Los filtros de Análisis no modifican el Resumen, que siempre muestra el período completo.

### Configuración, una sola vez

1. En [Google Cloud](https://console.cloud.google.com/apis/library), elegir un proyecto y habilitar **Google Sheets API** y **Google Drive API**.
2. En *Google Auth Platform*, configurar la pantalla de consentimiento. Si el tipo es *Externo*, agregarse como usuario de prueba.
3. En *Clientes*, crear uno de tipo **App de escritorio** y descargar el JSON.
4. Guardarlo en la raíz del proyecto como `google_credentials.json`. No se versiona.

### Publicar

```powershell
python -m brava.sheets               # crea la hoja, privada
python -m brava.sheets --compartir   # además, cualquiera con el enlace puede verla
```

La primera vez se abre el navegador para iniciar sesión. Al terminar, el script muestra el enlace y el identificador de la hoja. Guardar ese identificador en `.env` como `GOOGLE_SHEET_ID` para actualizar siempre la misma hoja y conservar el enlace.

Al actualizar se rehacen las tres pestañas, así que los cambios hechos a mano en ellas se pierden. Las pestañas agregadas por el equipo no se tocan.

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
