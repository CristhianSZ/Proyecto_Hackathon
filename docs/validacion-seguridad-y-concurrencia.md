# Validación de plantillas, seguridad y concurrencia (13 de diciembre de 2026)

## Plantillas

`cfn-lint` 1.63.0 sobre `infra/skeleton.yaml`, `infra/alarms.yaml`, `infra/storage.json` e `infra/investigation-destination.json`: sin hallazgos tras corregir un aviso (`!Sub` innecesario). Es validación de sintaxis y reglas generales; no sustituye una revisión de seguridad especializada.

## Revisión de seguridad (manual, sobre lo desplegado)

| Área | Estado |
| --- | --- |
| Acceso a la API | JWT de Cognito en todas las rutas; sin token, 401. Aislamiento por usuario comprobado (ver abajo). |
| CORS | Restringido al origen del panel (antes `*`). Otro origen no recibe `Access-Control-Allow-Origin`. |
| Límites | 5 peticiones por segundo (ráfaga 10) y cupos diarios por usuario (experimentos, investigaciones y banco). |
| IAM de la Lambda | Bedrock solo sobre los tres modelos usados; DynamoDB solo sobre la tabla y con las tres operaciones necesarias; S3 de lectura y escritura **solo en `runs/`, `investigations/` y `bench/`** (antes todo el bucket, incluida la carpeta `code/` con su propio código). Solo `s3:ListBucket` se concede sobre el bucket: sin él S3 responde «acceso denegado» en lugar de «no existe» al leer una clave ausente, y la condición por prefijo no funciona para esa comprobación. |
| Datos | Bucket privado, bloqueo de acceso público, cifrado AES256, versionado y política que rechaza tráfico sin TLS; tabla con cifrado y expiración de cupos. |
| Registros | Retención de 7 días; no contienen contraseñas ni tokens. |
| Inicio de sesión | Login administrado con PKCE; contraseña mínima de 12; sin enumeración de usuarios. **Registro abierto** (parámetro `AllowSignUp`): una función previa al registro confirma las cuentas al instante, sin verificar un correo, para que los jueces entren sin cuentas previas. |
| Abuso del registro abierto | Cualquiera puede crear cuentas, así que cada usuario tiene su cupo diario y además hay **topes globales diarios** (1.000 experimentos, 200 investigaciones y 300 ejecuciones del banco) más la limitación de 5 peticiones por segundo: el gasto máximo diario queda acotado aunque se creen muchas cuentas. Se cierra con `AllowSignUp=false`. |

**Límites y riesgos que quedan**
- La autenticación multifactor no está activada.
- Las cuentas no tienen correo verificado: no hay recuperación de contraseña y no se puede saber quién se registró. Las cuentas creadas por registro no se purgan solas.
- `ALLOW_USER_PASSWORD_AUTH` sigue activo como respaldo del formulario antiguo: quitarlo tras confirmar el login administrado.
- El token se guarda en `sessionStorage`; un fallo de scripting entre sitios podría leerlo.
- No se usa un firewall de aplicaciones web ni VPC; la protección contra abuso es la limitación de tasa y los cupos.
- El simulador de IAM de AWS devolvió `explicitDeny` incluso para las rutas permitidas (probablemente una política de la organización), así que el recorte de permisos se comprobó con las pruebas funcionales y no con el simulador.
- Falta una revisión con una herramienta de seguridad específica (por ejemplo `cfn-guard` o `checkov`).

## Concurrencia: dos jueces a la vez

`scripts/prueba_dos_jueces.py` crea dos cuentas temporales, las usa en paralelo contra la API desplegada y las borra al terminar. Resultado (16 de 16 comprobaciones), repetido tras recortar los permisos de S3:

- Cada juez crea sus 3 ejecuciones a la vez y las dos listas no se mezclan.
- Cinco peticiones simultáneas de la misma investigación producen una sola (mismo identificador, estado 202), y cada juez obtiene la suya.
- Un juez no puede leer, investigar, reintentar ni anotar la resolución de una ejecución ajena (404 o 400).
- Las dos investigaciones terminan en `completed` y el informe queda asociado a su ejecución.
- La última corrida del banco de pruebas es por usuario: la primera de B no hereda la de A.

**No cubierto:** pocas decenas de peticiones, no una prueba de carga; no se probó una caída de la Lambda a mitad de una investigación en la nube ni la recuperación automática (existe el reintento manual); no se probaron más de dos usuarios.
