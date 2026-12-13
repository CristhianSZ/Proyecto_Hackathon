# Simulador de decisiones: plan de implementación

**Continuación planificada:** el [banco de pruebas de calidad](plan-banco-pruebas-calidad.md) amplía este trabajo con escenarios reproducibles, cambios legítimos y medición de errores detectados y no detectados. Este documento conserva el historial del simulador; no implica que esa ampliación ya esté implementada.

Objetivo: mostrar cómo un lote evaluado puede cambiar una decisión de precios, mantener visible la última publicación aprobada e investigar evidencia sin presentar hipótesis como hechos. El caso de autos es demostrativo; los controles siguen siendo reutilizables bajo su contrato.

## Etapas y aceptación

1. **Comparación y decisión.** Calcular en código las diferencias de registros y mediana entre referencia y lote; mostrar referencia, evaluado y último publicado como valores separados, sin inferir pérdidas monetarias ni prometer protección cuando no exista publicación. Probar ausencia de referencia, base cero y lote incompleto.
2. **Tarjeta de investigación.** Mostrar motivo de retención, evidencia y orientación de revisión; mantener las hipótesis generadas por IA diferenciadas de hechos. La IA no decide la publicación.
3. **Cambio legítimo.** Simular una variación de precios presente tanto en fuente como en salida, comparada con la referencia histórica. Mantener inmutable la muestra original, indicar que es una simulación y mostrar que una señal estadística puede ser legítima. Cubrir lote limpio, alterado y variación en pruebas.
4. **Recorrido de protección y documentación.** Probar lote limpio, lote retenido y lote corregido; confirmar qué almacén y alcance de publicación usa cada entorno. Documentar explícitamente los límites, la procedencia y la protección realmente implementada.
5. **Revisión previa al despliegue.** Medir cambios en almacenamiento, invocaciones y tokens, actualizar estimaciones normal/pico y verificar saldo y alertas. Revisar pruebas y riesgos de la infraestructura AWS; no desplegar hasta cerrar presupuesto y autorizar el cambio correspondiente. No atribuir a AWS una funcionalidad solo probada localmente.

Commits descriptivos por funcionalidad. Las comparaciones deben seguir disponibles si Bedrock falla. Las modificaciones locales no crean ni actualizan recursos de AWS.

## Estado de esta implementación

- Etapas 1 a 3: implementadas localmente; la vista y el adaptador AWS se prepararon en el código, pero no están desplegados ni se han probado con AWS real. La tarjeta muestra un paso sugerido por regla, y conserva separado el texto de IA.
- Etapa 4: recorrido local limpio → retenido → corregido probado. Para AWS se agregó un puntero condicional por usuario que se escribe después de guardar el lote aprobado; la prueba usa una tabla y S3 simulados. Falta validar expresiones, permisos, fallos parciales y concurrencia real o emulada. Las aprobaciones históricas no se migran automáticamente: después de desplegar sería necesario evaluar un lote limpio para inicializar el puntero.
- Etapa 5: pendiente. El puntero agrega una lectura DynamoDB por consulta de resumen y una escritura condicional por lote aprobado, además de una lectura S3 del resultado; los datos adicionales de comparación aumentan ligeramente cada respuesta y objeto. No se añadieron servicios ni nuevas llamadas a Bedrock. Cuantificar estas operaciones junto con reintentos y la tarifa/modelo vigente antes de cualquier despliegue; no asumir costo cero.
