# Decisiones tomadas

Este documento cuenta qué decidimos durante el proyecto y por qué. El detalle, con los datos a la vista, está en el [notebook](../notebooks/analisis_reclamos.ipynb).

## Limpieza de datos

El archivo original tenía 418 filas y quedaron 400. Seguimos tres ideas: corregir solo lo que tiene una respuesta clara, dejar marcado lo que se modificó y no inventar datos.

- **Duplicados.** Había 18 filas repetidas. Comprobamos que eran copias exactas y dejamos una sola de cada una.
- **Fechas.** Venían en tres formatos distintos y las pasamos a uno solo. Leemos primero el día y después el mes, porque en los datos el primer número llega a 31 y el segundo nunca pasa de 11.
- **Zonas y canales.** La misma zona aparecía escrita de varias formas, como "CABA", "C.A.B.A." y "Capital Federal". Las unificamos con un catálogo. Si aparece un valor que no está en la lista, el proceso se detiene y avisa.
- **Zonas vacías.** Faltaban en 14 filas. Las completamos con la zona del mismo cliente, porque comprobamos que cada cliente pertenece a una sola.
- **Montos negativos.** Eran 5. Los tomamos como errores de signo y los pasamos a positivo, porque los comentarios son reclamos comunes y ninguno menciona una nota de crédito.
- **Montos vacíos.** Son 10 y quedaron vacíos. El reclamo se cuenta, pero no suma plata. Estimar un valor habría sido inventarlo.
- **Comentarios sin contenido.** Hay 16 vacíos, con "N/A" o con "Sin comentarios". Los clasificamos como Consulta/Sin Reclamo, sin consultar a Gemini.

## Columnas que agregamos

### Las que pedía el proyecto
Gemini lee cada comentario y completa:

- **`categoria_reclamo`:** el motivo del contacto.
- **`sentimiento`:** Positivo, Neutro o Negativo.
- **`urgencia`:** Alta, Media o Baja.

### La que sumamos porque creemos que aporta
- **`venta_afectada`:** indica si el cliente dice que perdió ventas o que no pudo vender el producto.

La agregamos porque la urgencia sola no alcanzaba para priorizar: 270 de los 373 reclamos quedaron en Alta. Con esta columna, esos 270 se reducen a 115 donde el cliente cuenta un efecto concreto en sus ventas, por $106,4 M en pedidos. Ahí conviene empezar.

El criterio es estricto: solo es "Sí" cuando el comentario lo dice. Un "No" significa que el cliente no lo mencionó, no que no haya perdido ventas.

### Las que sirven para seguir el rastro
- **`zona_inferida`:** la zona estaba vacía y la completamos.
- **`monto_corregido_signo`:** el monto era negativo y lo pasamos a positivo.
- **`sin_comentario`:** no había texto para clasificar.

## Uso de Gemini

- **Solo elige entre opciones cerradas.** Así no inventa categorías y los resultados se pueden agrupar.
- **Cada texto distinto se consulta una sola vez.** Los comentarios se repiten mucho: hay 29 textos distintos en 400 filas. Esto baja el costo y asegura que dos comentarios iguales reciban la misma respuesta.
- **Las respuestas quedan guardadas.** El notebook se puede volver a correr sin clave y siempre da el mismo resultado.
- **Cada columna nueva se consulta por separado.** En una primera prueba, sumar `venta_afectada` al mismo pedido cambió algunas respuestas anteriores. Separarlas lo evita.
- **Revisamos los 29 textos clasificados.** En esa revisión ajustamos el criterio de `venta_afectada`, que al principio era demasiado amplio.

## Análisis

- **"Monto con reclamo" es exposición, no pérdida.** Es el valor de los pedidos que tuvieron un reclamo. No sabemos cuánto de ese dinero se perdió realmente.
- **Las consultas y los elogios no cuentan como reclamos.** Por eso el análisis de riesgo usa 373 filas y no 400.
- **La última semana no aparece en los gráficos semanales.** Tiene un solo día de datos y parecería una caída que no existió.

## Para confirmar con el negocio

- **¿Los 5 montos negativos son errores o notas de crédito?** Si fueran notas de crédito, habría que tratarlos aparte.
- **¿Por qué 28 comentarios nombran un producto distinto al del pedido?** No los corregimos y usamos siempre el producto registrado.
- **¿Se puede sumar el número de lote y el transportista?** Con esos dos datos se podría confirmar la causa de los dos focos principales.
