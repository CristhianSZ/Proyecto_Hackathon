# Simulador de decisiones: plan de implementación

Objetivo: mostrar cómo un lote evaluado puede cambiar una decisión de precios, mantener visible la última publicación aprobada e investigar evidencia sin presentar hipótesis como hechos. El caso de autos es demostrativo; los controles siguen siendo reutilizables bajo su contrato.

## Etapas y aceptación

1. **Comparación y decisión.** Calcular en código las diferencias de registros y mediana entre referencia y lote; mostrar referencia, evaluado y último publicado como valores separados, sin inferir pérdidas monetarias ni prometer protección cuando no exista publicación. Probar ausencia de referencia, base cero y lote incompleto.
2. **Tarjeta de investigación.** Mostrar motivo de retención, evidencia y orientación de revisión; mantener las hipótesis generadas por IA diferenciadas de hechos. La IA no decide la publicación.
3. **Cambio legítimo.** Simular una variación de precios presente tanto en fuente como en salida, comparada con la referencia histórica. Mantener inmutable la muestra original, indicar que es una simulación y mostrar que una señal estadística puede ser legítima. Cubrir lote limpio, alterado y variación en pruebas.
4. **Recorrido de protección y documentación.** Probar lote limpio, lote retenido y lote corregido; confirmar qué almacén y alcance de publicación usa cada entorno. Documentar explícitamente los límites, la procedencia y la protección realmente implementada.
5. **Revisión previa al despliegue.** Medir cambios en almacenamiento, invocaciones y tokens, actualizar estimaciones normal/pico y verificar saldo y alertas. Revisar pruebas y riesgos de la infraestructura AWS; no desplegar hasta cerrar presupuesto y autorizar el cambio correspondiente. No atribuir a AWS una funcionalidad solo probada localmente.

Commits descriptivos por funcionalidad. Las comparaciones deben seguir disponibles si Bedrock falla. Las modificaciones locales no crean ni actualizan recursos de AWS.
