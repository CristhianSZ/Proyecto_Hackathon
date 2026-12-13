# Estado del proyecto (13 de diciembre de 2026)

## Implementado y verificado

| Área | Estado | Evidencia |
| --- | --- | --- |
| Motor de controles y laboratorio | Local y en AWS | Pruebas automáticas; escenarios sobre copias de la muestra |
| Retención y último publicado | Por usuario, en S3 | `tests/test_aws_panel.py`, prueba de dos jueces |
| Investigación con IA | Asíncrona, con reintento manual; Claude Haiku 4.5 con respaldo Nova Lite; hechos calculados por el motor | Probada de punta a punta en AWS |
| Banco de pruebas | 45 casos, local y en AWS, con explicación de cada punto ciego | `tests/test_bench.py`; [plan-banco-pruebas-calidad.md](plan-banco-pruebas-calidad.md) |
| Acceso | Login administrado de Cognito con PKCE y **registro abierto** (cuenta confirmada al instante, cerrable con `AllowSignUp=false`); JWT en la API; aislamiento por usuario; topes diarios por usuario y globales | Pruebas de PKCE; [validacion-seguridad-y-concurrencia.md](validacion-seguridad-y-concurrencia.md) |
| Límites de consumo | 5 peticiones por segundo y cupos diarios por usuario | Pruebas con almacén simulado y comprobación en AWS |
| Infraestructura como código | `infra/storage.json`, `skeleton.yaml`, `alarms.yaml`; `cfn-lint` sin hallazgos | [operacion-y-alertas.md](operacion-y-alertas.md) |
| Operación | Diagnóstico de AWS, comprobación de la preview, alarmas de CloudWatch | `tests/test_scripts.py`; señal de alarma probada |
| Concurrencia | Dos jueces simultáneos, 16 de 16 comprobaciones | `scripts/prueba_dos_jueces.py` |

El panel se publica en Amplify por carga manual de un zip y el código de la Lambda por un zip en S3: no hay una canalización de despliegue automática.

## No implementado o pendiente

- Autenticación multifactor, verificación de correo y recuperación de contraseña (el registro abierto no pide correo).
- Destinatario de las alarmas: existen y cambian de estado, pero ningún correo está suscrito.
- Recuperación automática de investigaciones interrumpidas (hoy solo reintento manual).
- Roles juez y administrador.
- Prueba de carga y prueba de caída de la Lambda a mitad de una investigación.
- Revisión con una herramienta de seguridad específica; quitar `ALLOW_USER_PASSWORD_AUTH` y el formulario de respaldo.
- Adaptador de Airflow (el comando `python -m silencio` puede invocarse desde una tarea).
- Carga de archivos propios desde el panel: descartada por ahora, porque los controles necesitan un contrato por conjunto de datos.

## Límites de los resultados

Las cifras del banco proceden de simulaciones con etiquetas controladas sobre una muestra de 961 avisos, sin fecha de extracción verificada. No miden errores de producción ni comparan con otras herramientas.

## Costos

Estimados y medidos en [banco-pruebas-despliegue-presupuesto.md](banco-pruebas-despliegue-presupuesto.md) y [diseno-asincrono-y-presupuesto.md](diseno-asincrono-y-presupuesto.md). Retiro de recursos: [retiro-recursos.md](retiro-recursos.md).
