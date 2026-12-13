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
- La recuperación de Cognito está configurada por correo o teléfono verificado, pero el registro actual no exige esos datos ni activa su verificación automática. El enlace de recuperación no garantiza que las cuentas puedan recibir un código; debe incorporarse un flujo de verificación y contemplar las cuentas existentes.
- Destinatario de las alarmas: existen y cambian de estado, pero ningún correo está suscrito.
- Recuperación automática de investigaciones interrumpidas (hoy solo reintento manual).
- Roles juez y administrador.
- Prueba de carga y prueba de caída de la Lambda a mitad de una investigación.
- Revisión con una herramienta de seguridad específica; quitar `ALLOW_USER_PASSWORD_AUTH` y el formulario de respaldo.
- Adaptador de Airflow (el comando `python -m silencio` puede invocarse desde una tarea).
- Carga de archivos propios desde el panel: descartada por ahora, porque los controles necesitan un contrato por conjunto de datos.

La interfaz informa problemas de conexión y conserva los resultados anteriores identificándolos cuando falla un experimento. La página para rutas inexistentes está disponible en local y en Amplify. En local responde con HTTP 404; en la comprobación de Amplify se observó una redirección a `/404.html` y respuesta final HTTP 200, por lo que queda pendiente corregir o investigar ese código de estado.

## Límites de los resultados

Las cifras del banco proceden de simulaciones con etiquetas controladas sobre una muestra de 961 avisos, sin fecha de extracción verificada. No miden errores de producción ni comparan con otras herramientas.

## Costos

Todo cobra por uso: no hay servidores ni costo fijo, salvo unas alarmas de CloudWatch (unos 0,30 USD al mes, o 0 dentro del nivel gratuito). Valores medidos o publicados (tarifas de referencia, a verificar en la consola):

| Operación | Medido | Costo aproximado |
| --- | --- | --- |
| Ejecutar el banco de 45 casos | unos 4,5 s en una Lambda de 512 MB | 0,00004 USD |
| Investigación con IA | unos 2.400 tokens de entrada y 430 de salida | medio centavo de dólar |
| Experimento (evaluación de un lote) | decenas de milisegundos de cómputo | del orden de 0,00001 USD |
| Panel (Amplify), Cognito, API, S3 y DynamoDB | dentro de los niveles gratuitos con este uso | prácticamente 0 |

**Cota diaria:** los topes globales (200 investigaciones, 300 ejecuciones del banco y 1.000 experimentos al día) más la limitación de 5 peticiones por segundo hacen que el gasto máximo de un día sea del orden de 1 USD, aunque se creen muchas cuentas. La cuenta tiene además un presupuesto mensual de 10 USD con alertas; las alertas avisan, no cortan el consumo.

El método y la medición del banco están en [banco-pruebas-despliegue-presupuesto.md](banco-pruebas-despliegue-presupuesto.md). Retiro de recursos: [retiro-recursos.md](retiro-recursos.md).
