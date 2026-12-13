# Guion del video (3 a 4 minutos)

Preparación: sesión iniciada con la cuenta de demo, panel limpio, escenario "Sin alteraciones" elegido. Haz un ensayo completo antes de grabar: la IA tarda 10 a 25 segundos en responder.

Actualización para el banco: mostrar «Ejecutar banco» y aclarar que, en esta batería simulada y con esta política, se detectan 25 de 25 errores etiquetados para detección y se bloquean 0 de 12 cambios válidos. Los ocho puntos ciegos se contabilizan aparte y pasan: pérdida bajo el umbral, error presente en la fuente, categoría inesperada, precios negativos o atípicos, año imposible, mayúsculas y texto corrupto. No afirmar que detecta el 100 % de los errores; los resultados no miden producción.

| Tiempo | En pantalla | Qué decir |
|---|---|---|
| 0:00–0:25 | Panel de inicio | "Un pipeline puede terminar bien y aun así publicar números equivocados. SILENCIO CERO compara cada lote con una referencia y decide si se publica." |
| 0:25–0:50 | Ejecutar "Sin alteraciones" | "Con un lote limpio no hay señales y el resultado queda aprobado: es el último valor publicado." Señalar la tarjeta "Último publicado". |
| 0:50–1:40 | Elegir "Pérdida de registros" al 60 % y ejecutar | "Simulo que se pierde el 60 % de los registros. El proceso no falla, pero el control de cobertura lo detecta: 0,40 frente a un umbral de 0,9." Mostrar "Lote retenido" y el gráfico. "La mediana casi no cambia, por eso mirar solo el precio no lo habría detectado." |
| 1:40–2:40 | Pulsar "Investigar con IA" | "Un agente en Amazon Bedrock consulta la evidencia con una herramienta y explica qué pasó." Mientras espera: "Corre en una función Lambda; el estado se guarda en DynamoDB." Leer HECHOS: cifras calculadas por el motor, no por el modelo. HIPÓTESIS: "causas posibles, marcadas como no confirmadas". |
| 2:40–3:10 | Ejecutar "Cambio de escala de precios" al 30 % e investigar | "Ahora la cantidad de registros no cambia, pero los precios sí. El patrón es distinto y la IA propone otras causas: escala o unidad." |
| 3:10–3:30 | Escribir una nota de resolución | "El lote sigue retenido hasta que alguien lo revisa. Queda registro de qué se hizo." |
| 3:30–4:00 | Diagrama o repositorio | "Todo en AWS: Amplify, Cognito, API Gateway, Lambda, S3, DynamoDB y Bedrock, con límites diarios por usuario. Los controles detectan señales conocidas; no garantizan ausencia de errores." |

Qué no decir: que detecta cualquier error, o que la IA confirma causas.

Respaldo: graba una toma extra con los dos escenarios ya ejecutados por si la IA tarda en directo.
