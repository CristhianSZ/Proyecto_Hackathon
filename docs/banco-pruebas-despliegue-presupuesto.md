# Banco de pruebas en AWS: diferencias, riesgos y presupuesto (etapa 7)

Estado: estudio. **No se ha desplegado nada del banco.** La versión en AWS (Amplify, Cognito, API Gateway, Lambda, S3, DynamoDB, Bedrock) no tiene las rutas `/api/bench*` ni la sección del panel (se oculta cuando hay `apiBase`). El banco funciona solo en el laboratorio local. Desplegarlo requiere acordar este presupuesto.

## Diferencias entre lo local y lo desplegado

| Tema | Local | Para llevarlo a AWS |
| --- | --- | --- |
| Ejecución | `POST /api/bench` en el servidor local | Misma lógica de `silencio/bench.py` dentro de la Lambda existente, con ruta `POST /api/bench` bajo el autorizador JWT |
| Última corrida (comparar versiones) | Archivo `bench_last.json` junto a la base SQLite | Un objeto `bench/<sub>/last.json` en S3 por usuario |
| Catálogo importado | Hasta 200 KB, solo JSON, validado | Igual; el tope de 10 KB del cuerpo de `/api/*` debe subir solo para esta ruta (API Gateway admite hasta 10 MB) |
| Aislamiento | Un solo usuario | Cada usuario solo ve su última corrida; el catálogo no contiene filas de datos |
| Memoria de la Lambda | — | Hoy 128 MB (el panel usa ~103 MB); el banco copia las 961 filas por caso, por lo que hay que subir a 512 MB antes de desplegar |
| Cupo | — | Añadir un cupo diario (por ejemplo 20 ejecuciones por usuario) con el mismo contador atómico de DynamoDB |
| Concurrencia | — | El límite de la cuenta es 10 y no se puede reservar; el límite de 5 peticiones por segundo de la API ya acota el uso |

## Estimación de costo (supuestos, no medición en AWS)

Medido en local: banco completo de 30 casos en 0,42 s (14 ms por caso), respuesta de 10 KB. Se supone el doble de tiempo en Lambda, 2 s por ejecución con 512 MB (0,5 GB), por arranque en frío y menor CPU. Precios de referencia usados en la planificación (Lambda 0,0000166667 USD por GB-s, 0,20 USD por millón de solicitudes; verificar Ohio y créditos).

| Escenario | Ejecuciones | Lambda (GB-s × tarifa + solicitudes) | Escrituras de cupo y última corrida | Estimado |
| --- | --- | --- | --- | --- |
| Normal: 10 jueces × 5 ejecuciones | 50 | 50 × 1 GB-s × 0,0000166667 ≈ 0,0008 USD | 50 escrituras DynamoDB y S3: centavos o menos | < 0,01 USD |
| Pico: 10 jueces × 100 ejecuciones | 1.000 | 1.000 × 1 GB-s ≈ 0,017 USD | 1.000 escrituras: < 0,01 USD | < 0,05 USD |

Sin IA: el banco no llama a Bedrock, así que no añade tokens. Logs: unos pocos KB por ejecución; retención ya fijada en 7 días. Transferencia: 10 KB por respuesta (10 MB en el pico). Amplify: sin cambios de alojamiento; un despliegue del panel cuenta como una compilación. Reintentos: la API no reintenta automáticamente.

Con un saldo de créditos de USD 139,98 (observado el 12 de diciembre) y un presupuesto de USD 10 al mes con alertas, el costo incremental es despreciable. Las alertas avisan, no cortan el consumo. Antes de desplegar hay que recalcular con la memoria definitiva y confirmar tarifas de Ohio.

## Pruebas que deben pasar antes de desplegar

1. `python -m unittest discover -s tests` (74 pruebas locales hoy).
2. Prueba de integración con la Lambda real: ejecutar el banco, verificar que el resumen coincide con el local, y que un usuario no ve la última corrida de otro.
3. Rechazo de catálogos con campos no permitidos, parámetros no numéricos o de texto largo, más de 200 casos y más de 200 KB (cubierto localmente).
4. Verificar que el cupo diario devuelve 429 al pasarse.

## Límites de lo medido

Las etiquetas son verdad controlada de la simulación; no miden errores de producción. No se midió tiempo frente a revisión manual: hacerlo exigiría una prueba con personas, y no se afirma superioridad. Los puntos ciegos conocidos son: pérdida de registros bajo el umbral de cobertura, error ya presente en la fuente y categorías inesperadas (no hay control de categorías). Quedan sin cubrir: cambios de esquema parciales, tipos de dato mezclados, y errores sin fuente independiente de comparación.
