# Propuesta de estándar de calidad para Silencio Cero

Basada en buenas prácticas generales de calidad de datos y contrastada con el código local del proyecto. Las reglas, prioridades y umbrales de esta propuesta son una adaptación al panel, no una norma ni un ranking estadístico de frecuencia de errores.

## Catálogo de riesgos y cobertura actual

| Riesgo o error | Cobertura local actual | Propuesta para el estándar |
|---|---|
| Pérdida de registros o lote vacío | **Parcial.** `coverage` retiene por debajo de 90 % de IDs de la fuente; una pérdida menor pasa. La fuente vacía se retiene. | Definir cobertura por conjunto y criticidad, mostrar cantidad y porcentaje perdido; comparar por partición cuando corresponda. No asumir que toda baja histórica es un error. |
| Duplicados o identificadores ausentes | **Parcial.** Se exige ID único y no vacío en fuente y salida; la muestra usa IDs por posición, no estables entre capturas. | Exigir clave de negocio estable y comprobar duplicados según la granularidad acordada. Identificar explícitamente cuándo no es posible comparar capturas. |
| Nulos y campos obligatorios | **Parcial.** Campos y proporción máxima son configurables; la política de demo solo exige `id`. | Acordar obligatoriedad y umbrales por campo y etapa; por ejemplo, decidir si precio y combustible son obligatorios. Reportar campo, cantidad y ejemplos. |
| Tipos y formatos incorrectos | **Parcial.** Se rechaza un valor numérico no finito o no convertible en el campo de valor; la frescura opcional exige fechas ISO con zona horaria. No hay validación general de tipos o formatos. | Agregar tipos, formatos y reglas por campo al contrato, con pruebas de valores inválidos y válidos. |
| Cambio de esquema | **Parcial.** La ausencia de precio puede detectarse indirectamente al compararlo con la fuente; no existe un control general de columnas y tipos, ni de versiones de esquema. | Comparar el contrato versionado con la entrada y salida: campos obligatorios eliminados, renombres y cambios de tipo; tratar columnas nuevas según política de compatibilidad. |
| Precio alterado, escala o moneda incorrecta | **Parcial.** Se compara exactamente el campo de valor entre fuente y salida por ID; el banco simula escala y conversión. No identifica errores presentes en ambas ni valida unidades o moneda. | Añadir reglas de dominio y metadatos de unidad/moneda; definir transformaciones legítimas antes de comparar para evitar falsos positivos. |
| Valores imposibles o categorías inesperadas | **No cubierto de forma general.** El banco reconoce categorías inesperadas y errores presentes en fuente como puntos ciegos. | Configurar rangos y catálogos por campo; ante un valor nuevo, advertir o retener según contrato, contemplando cambios legítimos. |
| Datos desactualizados, futuros o tardíos | **Parcial y opcional.** Se evalúa la fecha válida más reciente del lote; no detecta filas antiguas o sin fecha si otra fila es reciente. La muestra de demo no conserva fecha de extracción. | Registrar fecha fiable de extracción y evento, cobertura de fechas y antigüedad por partición o fila; definir tolerancia de llegada tardía según uso. |
| Deriva de distribución o cambio atípico | **Parcial.** La variación de mediana supera un umbral configurable y genera una advertencia no bloqueante; se muestran medianas por grupo. | Añadir señales por grupo y distribución con tamaño mínimo de muestra, referencia y ventana explícitos. Una anomalía es evidencia para revisar, no prueba automática de error. |
| Comparación incorrecta tras transformaciones o uniones | **Parcial.** La comparación directa del valor funciona cuando se espera conservarlo; no verifica reglas de transformación, cardinalidad de joins ni integridad entre tablas. | Declarar granularidad, correspondencia fuente-destino y transformaciones esperadas; probar filas perdidas o multiplicadas en uniones e integridad referencial cuando aplique. |
| Fallos invisibles de ingestión o ausencia de ejecución | **No cubierto por la evaluación de un lote.** El panel evalúa lo que recibe; si no llega una ejecución, no puede inferirlo por sí solo. | Monitorizar ejecuciones esperadas, fallos, duración, latencia y volumen; definir responsable y canal de alerta. |
| Falta de contexto y trazabilidad | **Parcial.** Hay resultados, evidencias e historial de ejecución; la muestra histórica no tiene fecha verificada ni claves estables entre capturas. | Registrar origen, fecha de extracción, versión de contrato, ejecución, transformaciones y responsable; conservar evidencia suficiente para investigar. |

## Reglas de decisión propuestas

1. Cada conjunto define propietario, granularidad, clave, campos, tipos, unidades, reglas, umbrales, referencia y vigencia. No reutilizar automáticamente el 90 % de cobertura o el 5 % de nulos de la demo como umbrales universales.
2. **Retener** cuando se incumple un contrato crítico acordado: por ejemplo, clave no válida, esquema incompatible o dato imprescindible ausente. **Advertir** cuando se observa una anomalía que podría ser legítima; permitir revisión documentada. Registrar explícitamente los controles no aplicables o no evaluables.
3. Presentar por hallazgo: regla y versión, estado, severidad, valor observado, umbral, cantidad afectada, ejemplos seguros y limitaciones. Mantener separadas las observaciones de las hipótesis de la IA.
4. Comprobar cada regla en el banco con un caso que debe detectarse, un cambio válido y condiciones de borde; medir errores detectados y falsas retenciones. Incluir errores presentes en la fuente y casos bajo umbral.
5. No tratar la comparación con la fuente como garantía de verdad: fuente y salida pueden compartir el mismo error. Tampoco extrapolar los resultados del banco simulado a producción.

## Orden sugerido de incorporación

1. **Contrato por campo y esquema:** obligatoriedad, tipos, categorías y unidades; cubrir los puntos ciegos de la fuente y los cambios de esquema.
2. **Frescura y claves fiables:** obtener metadatos reales y ampliar la comprobación por fila o partición, después de acordar la semántica de las fechas.
3. **Transformaciones y uniones:** validar reglas esperadas y cardinalidades, evitando aplicar igualdad directa a conversiones legítimas.
4. **Observabilidad y trazabilidad:** detectar ejecuciones ausentes y registrar versiones, origen y responsables. Estas medidas requieren integración con el pipeline, no solo cambios visuales.

## Alcance de la revisión

Revisión estática de `silencio/engine.py`, `data/policy.json`, `data/bench_cases.json`, interfaz y documentación local. El catálogo describe el código inspeccionado; no verifica que la versión desplegada en AWS coincida con él ni agrega controles nuevos. El banco documentado contiene 45 casos simulados; ocho están identificados como puntos ciegos. Antes de implementar, acordar contratos y ejemplos con los responsables de cada conjunto.
