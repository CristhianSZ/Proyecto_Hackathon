# Seguimiento de la preparación de la preview

La planificación de referencia con el desglose, dependencias y criterios de aceptación está en [planificacion-MCP.md](../../Bootcamp%20Fundamentos%20de%20AWS%20-%20Codigo%20Facilito/planificacion-MCP.md), sección 8. Este archivo registra el punto de partida dentro del repositorio; la planificación principal vive fuera de este repositorio y sus modificaciones no quedan incluidas en este historial Git.

Estado al 12 de diciembre de 2026:

1. Recuperación de trabajos: flujo local implementado con supervisor, dos intentos, registro de fallos en SQLite, recuperación manual en el panel y protección frente a resultados tardíos. Pruebas locales de concurrencia, reinicio y HTTP. Existe plantilla separada para conectar el destino de fallos Lambda a S3; falta integrarla con la función real, validarla con cfn-lint y probarla. El supervisor cloud, el panel AWS y las pruebas del flujo AWS completo siguen pendientes.
2. Límites de consumo: parciales. Implementados límites locales de concurrencia, trabajos activos, reintento manual, consultas del panel y llamadas/herramientas del modelo; faltan límites atómicos y efectivos de AWS, contabilización de todos los intentos y actualización del presupuesto. Ver [recuperación local](recuperacion-local.md).
3. Panel asíncrono: parcial; estados y recuperación locales implementados. Pendiente conexión autenticada a AWS y validación del flujo completo.
4. Adaptadores y flujo AWS: parciales (`6b82561`, `22e49bd`, `26f43db`, `52e6dd1`).
5. Publicación y datos: parcial, solo demo local.
6. Identidad y permisos: pendientes.
7. Infraestructura como código: parcial; almacenamiento preparado (`1cf3fea`).
8. Evidencia y explicación: parcial; hay comparaciones incorrectas en respuestas de Ollama.
9. Pruebas funcionales y calidad: parciales.
10. Integración y concurrencia: pendientes para el flujo AWS completo.
11. Validación de plantillas y seguridad: pendiente con herramientas especializadas.
12. Costos y preparación de preview: pendiente recalcular con recuperación manual.

La primera preview y la prueba real de Bedrock son posteriores a estas etapas. No hay recursos desplegados por esta preparación. Se crearán commits adicionales por funcionalidad y se actualizará el estado al concluir cada etapa verificable.
