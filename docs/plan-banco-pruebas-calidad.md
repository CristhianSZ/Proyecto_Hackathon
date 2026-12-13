# Banco de pruebas de calidad de datos

## Objetivo y alcance

Medir con casos reproducibles qué detectan los controles, qué errores conocidos pasan y si bloquean cambios válidos. El scraper de autos y su JSON son el primer ejemplo; los campos y contratos deben poder configurarse para otros datos tabulares. Esto aplica pruebas de software a controles de datos: no se afirma que sea una idea inédita ni una comparación ganada frente a productos existentes o Claude.

El banco trabaja sobre copias aisladas. Los casos de prueba no publican lotes, no alteran el último aprobado y no llaman a IA por defecto. Un resultado aceptado no demuestra ausencia de errores desconocidos. El alcance inicial es local; la versión cloud existente puede diferir de este repositorio. No desplegar cambios hasta revisar y aceptar el presupuesto actualizado.

## Punto de partida comprobado en el código

- `engine.py` ya simula lote limpio, pérdida, cambio de escala y cambio legítimo de precio en fuente y salida. Las simulaciones usan copias y afectan las primeras filas; aún no son un catálogo parametrizable de casos reproducibles con semilla.
- Existen controles de fuente vacía, identificadores ausentes o duplicados, cobertura, identificadores desconocidos, campos requeridos, número inválido, discrepancia del valor frente a fuente y frescura opcional. El cambio de mediana es informativo, no bloqueante. La política de la demo exige ID, no precio; no atribuirle controles adicionales.
- Hay comparación de métricas, retención y último lote aprobado en local; una investigación con IA es opcional. Las pruebas actuales cubren varios controles y un cambio legítimo, pero no producen matriz de detección, falsos positivos y negativos, ni guardan una batería portable.
- El CLI acepta CSV y lista JSON bajo una política. La muestra `data/autos.csv` contiene 961 filas; sus IDs generados por posición sirven dentro de esa copia, no para vincular extracciones diferentes. No se dispone de fecha de extracción verificada. La frescura utiliza la fecha válida más reciente del lote: no garantiza que cada fila sea reciente.
- El plan previo `plan-simulador-decisiones.md` registra trabajo local y diferencias de despliegue; sus notas históricas no prueban por sí mismas el estado de AWS actual. Confirmar versión desplegada antes de atribuirle funciones nuevas.

## Datos vivos y criterio de evaluación

Los datos pueden cambiar legítimamente: altas, bajas, modificación de precios, proporciones y categorías. Comparar una instantánea histórica con una nueva no basta para decidir que existe corrupción. Cuando se comparan fuente y salida de una misma corrida, deben corresponder al mismo corte y transformación esperada; cualquier diferencia permitida debe declararse. Para comparar capturas sucesivas se requieren claves estables y semántica de altas/bajas: si faltan, informar «no comparable», no inferir pérdida de registros. La muestra de autos con IDs por posición no valida continuidad entre corridas reales.

Cada caso declara explícitamente su intención y expectativa: error que debe bloquearse, cambio válido que debe aprobarse o señal que debe advertir sin bloquear. Una alerta por cambio legítimo no equivale por sí sola a falso positivo de bloqueo. Registrar por separado detección de señal y decisión; calcular falsos positivos y negativos únicamente respecto de etiquetas y reglas explícitas, con denominadores y «no evaluable» cuando falten datos. Las etiquetas son verdad controlada de la simulación, no prueba de lo ocurrido en producción. La ausencia de señal no equivale a dato sano.

## Catálogo priorizado

| Caso | Tratamiento y prioridad |
| --- | --- |
| Lote limpio; pérdida sobre y bajo umbral; cambio de escala | Primera batería; comprobar límites y dejar visible cuando la política deja pasar una pérdida menor al umbral. |
| Duplicados e IDs ausentes/desconocidos; nulos de campo requerido; números inválidos | Primera batería según contratos explícitos; distinguir campo opcional. |
| Cambio válido de precio, altas/bajas legítimas y cambio de proporciones | Primera batería; fuente y salida del mismo corte coherentes; comparación histórica sin declarar fraude o fallo solo por diferencia. |
| Fechas ausentes, antiguas o futuras; lote vacío | Segunda ampliación con reloj fijo y política de frescura; documentar semántica por lote frente a por fila. |
| Unidad o moneda cambiada, categorías inesperadas y cambio de esquema | Ampliación solo con contrato explícito y datos pertinentes; si no hay control, mostrar brecha, no prometer detección. |
| Valores plausibles pero erróneos, error ya presente en la fuente y errores combinados | Casos de límite para evidenciar puntos ciegos; sin fuente independiente no siempre hay forma de saber que son erróneos. |

Agregar tantos casos como sean verificables y relevantes; no prometer cobertura universal. Fijar semilla, selección de filas y reloj cuando aplique; incluir casos de frontera, intensidad cero y 100 %, entradas vacías y datos insuficientes. No asumir que el modelo o el cambio estadístico puede determinar por sí solo si el cambio es legítimo.

## Etapas, pruebas y commits

1. **Inventario y especificación.** Registrar controles y sus límites, definir formato de caso versionado con política, identificación/hash de muestras, transformaciones, semilla/reloj, etiquetas, resultados esperados y alcance. Pruebas: validación de formato, campos obligatorios y versiones incompatibles. Commit: `docs: definir banco de pruebas de calidad`.
2. **Motor de casos aislados.** Implementar generadores deterministas y no mutantes para el primer catálogo, con selección configurable y sin grabar en publicación. Pruebas: repetibilidad, inmutabilidad, intensidades y límites, fuente y salida coherentes para cambios válidos. Commit: `feat: generar casos reproducibles de calidad`.
3. **Evaluación y matriz.** Ejecutar casos con las políticas actuales y mostrar señal, decisión, esperado/observado, detecciones, errores no detectados, bloqueos incorrectos y no evaluables. Mantener separadas advertencias y retenciones; no usar IA como juez. Pruebas: matriz con ejemplos etiquetados, umbrales exactos, denominadores cero y aislamiento de publicación. Commit: `feat: medir cobertura de controles de calidad`.
4. **Datos vivos y límites de comparación.** Casos de altas y bajas, variación en fuente y salida, referencias no comparables y claves estables configurables. Mantener la señal histórica separada de contradicciones intra-corrida; no generalizar IDs sintéticos de autos. Pruebas: cambios válidos aprobados según política, advertencias diferenciadas y ausencia de inferencias con IDs inválidos. Commit: `feat: evaluar cambios legitimos y referencias comparables`.
5. **Regresión portable y panel.** Exportar e importar casos versionados sin datos privados por defecto; vista del caso, política y evidencia, con reproducción y comparación por versión. Limitar tamaño, validar entrada y no ejecutar código incluido en archivos. Pruebas: ida y vuelta, entradas inválidas, datos sensibles ausentes, aislamiento, ejecución desde panel y regresión tras cambio de política. Commit: `feat: reproducir y visualizar pruebas de regresion`.
6. **Ampliación y evaluación honesta.** Añadir casos priorizados con valor y pruebas, incluyendo fallos no detectados; documentar resultados observados y controles faltantes. Comparar un recorrido concreto con revisión manual y medir tiempo solo si se prueba con personas; no afirmar superioridad no medida. Commit por funcionalidad o grupo coherente: `test: ampliar escenarios de calidad`.
7. **Preparación AWS y presupuesto.** Revisar diferencias con lo desplegado; evaluar aislamiento por usuario, concurrencia, límites de entradas y operaciones. Estimar normal y pico: ejecuciones × casos × tamaño, duración/memoria Lambda, lecturas/escrituras S3 y DynamoDB, API, transferencia, Amplify/builds, logs y retención, posibles reintentos e investigaciones Bedrock/tokens si se activan. Comparar con saldo vigente y alertas; alertas no son corte inmediato. Verificar pruebas de integración y seguridad. Actualizar estimación con precios y supuestos vigentes; no desplegar antes de revisar presupuesto y acordar el paso. Commit: `docs: evaluar costos y despliegue del banco`.

Las etapas son entregables locales y pueden dividirse en commits menores; no se da por completada una etapa solo por escribir su plan. Las pruebas existentes deben seguir pasando. El video y la documentación solo mostrarán como implementadas las capacidades efectivamente verificadas y precisarán si se ejecutaron localmente o en AWS.

## Estado (13 de diciembre de 2026)

Etapas 1 a 3 implementadas en local: formato de caso versionado (`data/bench_cases.json`, versión 1), generadores deterministas con semilla que trabajan sobre copias (`silencio/bench.py`) y matriz de detección. Se ejecuta con `python -m silencio.bench` (código de salida 1 si hay errores sin detectar, bloqueos incorrectos, regla distinta o señal ausente). No publica lotes, no usa IA y no toca AWS.

Resultado con la política actual de la demo (23 casos sobre `data/autos.csv`):

- Errores etiquetados: 13 de 13 detectados, todos con la regla esperada.
- Cambios válidos (cambio de precio, altas, bajas, lote limpio, intensidad cero, fecha reciente): 8 de 8 aprobados; el cambio total de precio advierte con `median_change` sin bloquear.
- Puntos ciegos documentados (no cuentan como fallo del control): pérdida del 5 % por debajo del umbral de cobertura y error que ya viene en la fuente. Ambos pasan.

Estas etiquetas son verdad controlada de la simulación, no medición en producción. Quedan pendientes las etapas 4 a 7: claves estables y referencias no comparables, exportación/importación y vista en el panel, ampliación (unidad o moneda, categorías, esquema, errores combinados) y revisión de despliegue y presupuesto antes de subir nada a AWS.
