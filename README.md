# SILENCIO CERO

**Detecta errores silenciosos en tus datos antes de que lleguen a tus decisiones.** Un pipeline puede terminar sin fallar y aun así publicar números equivocados: faltan registros, cambia una escala, se corrompe una columna. SILENCIO CERO compara cada lote con una referencia, retiene la publicación cuando un control lo exige, conserva la evidencia y usa un agente de IA para proponer hipótesis y próximos pasos. El primer caso de demostración son avisos de autos usados.

Proyecto del hackathon de Código Facilito, reto «Productividad laboral».

## Cómo evaluarlo en unos minutos

Video de la demo completa en AWS (panel desplegado, Cognito, experimento, investigación con Bedrock y banco de pruebas): [demo-video/output/silencio-cero-aws-completo.mp4](demo-video/output/silencio-cero-aws-completo.mp4).

1. Abre el panel desplegado en AWS: <https://main.d2czy28tdv2sn5.amplifyapp.com>, pulsa «Continuar con Cognito» y, si no tienes cuenta, «Crear una cuenta» (la cuenta queda confirmada al instante, sin correo, con una contraseña de al menos 12 caracteres).
2. Elige «Pérdida de registros» al 60 % y pulsa «Ejecutar experimento»: el lote queda retenido y el panel muestra qué control lo detuvo y con qué valores.
3. Pulsa «Investigar con IA»: un agente de Amazon Bedrock consulta la evidencia con una herramienta y propone hipótesis (no confirmadas) y próximos pasos. Las cifras vienen del motor, no del modelo.
4. En «Banco de pruebas» pulsa «Ejecutar banco»: 45 casos reproducibles. Hoy detecta 25 de 25 errores etiquetados, no bloquea ninguno de los 12 cambios válidos y muestra 8 puntos ciegos conocidos con la razón de cada uno.

## Problema e impacto

Un pipeline puede terminar «con éxito» y publicar números equivocados: la extracción trae el 40 % de los registros, una conversión divide un precio por 100, una columna cambia de nombre. Nadie recibe un error, así que el dato incorrecto llega al informe y se descubre tarde, cuando alguien ya decidió con él. SILENCIO CERO nació de un pipeline real de extracción y carga de avisos de autos (scraper, Prefect y Airflow) del proyecto de estudio, donde esta situación es posible.

**Para quién es**
- **Equipos de datos pequeños y medianos** sin una plataforma de observabilidad: una herramienta serverless, sin servidores que mantener y con costo por uso.
- **Quien recibe cargas de terceros** (proveedores, scrapers, exportaciones): compara cada carga con su fuente antes de publicarla.
- **Formación en ingeniería de datos**: el banco de pruebas enseña qué error atrapa cada control y cuáles no.

**Qué cambia en la práctica**
- El lote sospechoso se **retiene** y se conserva el último publicado, en lugar de contaminar la salida.
- La **evidencia** queda guardada: qué control saltó, con qué valores y qué registros.
- En unos 15 a 25 segundos hay un informe con hechos calculados, hipótesis no confirmadas y comprobaciones concretas, en vez de investigar a mano.
- Se puede integrar en un pipeline: `python -m silencio` devuelve 0 si aprueba y 1 si retiene.

No se midió el ahorro de tiempo con personas ni se ha usado con datos de producción: el impacto descrito es el que permite el diseño y lo que muestra la demostración.

## Frente a otras alternativas

Existen herramientas maduras de calidad de datos, como Great Expectations y Soda (bibliotecas donde el equipo escribe reglas que se ejecutan dentro del pipeline), y AWS Glue Data Quality o Deequ (reglas sobre grandes volúmenes con Glue o Spark). Este proyecto no las reemplaza ni se comparó su rendimiento con ellas; propone un enfoque distinto para lotes pequeños y medianos.

| | SILENCIO CERO | Bibliotecas de reglas | Servicios para grandes volúmenes |
| --- | --- | --- | --- |
| Qué hace por sí solo | Compara el lote con su fuente y la referencia, **retiene la publicación**, guarda la evidencia y **explica con IA** | Ejecuta las reglas que el equipo escribe; qué hacer con el resultado depende del pipeline | Ejecuta conjuntos de reglas sobre tablas grandes |
| Infraestructura | Serverless, sin costo fijo | Un entorno donde ejecutar el código | Trabajos de Glue o clústeres de Spark |
| Escala hoy | Hasta 5.000 filas y 5 MB por lote | Depende del motor que las ejecute | Millones de filas |
| Medición de sus propios controles | Banco de 45 casos con **puntos ciegos publicados** | No incluido | No incluido |

**Datos medidos de este proyecto**
- Una ejecución del banco de 45 casos tarda unos 4,5 s en una Lambda de 512 MB: del orden de 0,00004 USD con la tarifa publicada de Lambda.
- Una investigación usa unos 2.400 tokens de entrada y 430 de salida: del orden de medio centavo de dólar con las tarifas de referencia del modelo (a verificar).
- Costos medidos y cota diaria de gasto en [docs/estado-del-proyecto.md](docs/estado-del-proyecto.md#costos) y [docs/banco-pruebas-despliegue-presupuesto.md](docs/banco-pruebas-despliegue-presupuesto.md).

Para volúmenes grandes, las herramientas de la última columna son la opción adecuada; el límite de 5.000 filas es de esta versión, no del enfoque.

## Qué incluye

- **Motor de controles** (`silencio/engine.py`): cobertura, identificadores, campos obligatorios, números inválidos, contradicción con la fuente, frescura y cambio de mediana, con evidencia por regla y retención del lote.
- **Laboratorio** (panel web): simula errores sobre copias de la muestra y compara referencia, lote evaluado y último publicado.
- **Agente de investigación** (Amazon Bedrock): consulta la evidencia con una herramienta de solo lectura, con límites de pasos y de uso.
- **Banco de pruebas** (`silencio/bench.py`, `data/bench_cases.json`): mide qué detectan los controles y dónde están sus límites.
- **Infraestructura como código** (`infra/`) y **operación** (`scripts/`): Cognito con PKCE, API HTTP con JWT, Lambda, S3, DynamoDB, alarmas, diagnóstico y comprobación de la preview.

## Límites que conviene conocer

- Los controles detectan señales conocidas; que no haya alertas no prueba que los datos estén bien. El banco muestra 8 errores comunes que hoy pasan sin señal.
- La IA explica y propone; no decide. La retención del lote la deciden reglas deterministas.
- Los resultados del banco son de simulaciones sobre una muestra de 961 avisos de un proyecto de estudio, sin fecha de extracción verificada, no de producción.
- Lo que quedó pendiente está en «Mejoras a futuro».

## Mejoras a futuro

No se incorporaron por falta de tiempo durante el hackathon; ninguna de estas mejoras está implementada.

**Agente de investigación**
- Hoy la herramienta `obtener_evidencia` no recibe argumentos y suma una llamada al modelo sin aportar información. Simplificarlo a una sola llamada con la evidencia en el mensaje, o darle herramientas de lectura con parámetros y límites (registros afectados por regla, comparación con el último publicado, historial) si una evaluación muestra que mejora el resultado.
- Que los hechos los escriba el código y el modelo solo proponga hipótesis y próximos pasos.
- Respuesta con esquema, validada en código (ninguna cifra que no esté en la evidencia, hipótesis marcadas como no confirmadas), con un reintento que informe el error concreto antes de marcar el informe para revisión.
- Un conjunto de evaluación propio del agente (un caso por escenario del laboratorio, casos sin patrón e intentos de inyección en los datos, varias corridas por caso) como requisito antes de cambiar el prompt o el modelo.
- Reintentos con espera exponencial ante errores temporales de Bedrock antes de pasar al modelo de respaldo, y registrar versión del prompt, latencia y costo por llamada.
- Una tabla de causas conocidas por control, para proponer hipótesis verificables también cuando no hay un patrón.
- Quitar la evidencia duplicada que hoy se envía al modelo.

**Controles**
- Controles de categorías y de valores fuera de rango (precios negativos o atípicos, año imposible), que hoy son puntos ciegos del banco de pruebas.
- Lotes de más de 5.000 filas.

**Plataforma** (detalle en [docs/estado-del-proyecto.md](docs/estado-del-proyecto.md))
- Autenticación multifactor, verificación de correo y recuperación de contraseña.
- Destinatario de las alarmas, recuperación automática de investigaciones interrumpidas, roles juez y administrador y prueba de carga.
- Adaptador de Airflow.

## Estructura del repositorio

| Carpeta | Contenido |
| --- | --- |
| `silencio/` | Motor, laboratorio local, banco de pruebas y adaptadores de AWS (`silencio/aws/`) |
| `web/` | Panel (HTML, JavaScript y PKCE) |
| `infra/` | Plantillas de CloudFormation: almacenamiento, API y Lambda, alarmas |
| `scripts/` | Diagnóstico de AWS, comprobación de la preview y prueba de dos jueces (PowerShell y Python) |
| `data/` | Muestra de autos, política de controles y catálogo del banco de pruebas |
| `tests/` | Pruebas automáticas |
| `docs/` | Diseño, operación, seguridad, costos y planes |

**Pruebas:** `python -m unittest discover -s tests` (algunas requieren Windows y Node.js y se omiten si no están).

## Arquitectura y documentación

La arquitectura resumida está en «Versión en AWS», más abajo. Los demás diagramas (arquitectura por capas, casos de uso, evaluación de un lote, investigación asíncrona, registro con PKCE, banco de pruebas, límites y despliegue) están en [docs/arquitectura-y-flujos.md](docs/arquitectura-y-flujos.md).

| Documento | Contenido |
| --- | --- |
| [docs/guia-de-uso.md](docs/guia-de-uso.md) | Cómo usar el panel, qué significa cada resultado y problemas frecuentes |
| [docs/arquitectura-y-flujos.md](docs/arquitectura-y-flujos.md) | Diagramas de arquitectura y de cada flujo, y datos almacenados |
| [docs/referencia-api.md](docs/referencia-api.md) | Rutas, formatos, códigos de estado y límites |
| [docs/estado-del-proyecto.md](docs/estado-del-proyecto.md) | Qué está hecho, con qué evidencia, y qué falta |
| [docs/validacion-seguridad-y-concurrencia.md](docs/validacion-seguridad-y-concurrencia.md) | Revisión de seguridad, riesgos y prueba de dos jueces |
| [docs/operacion-y-alertas.md](docs/operacion-y-alertas.md) | Diagnóstico, comprobación de la preview, alarmas y login con PKCE |
| [docs/plan-banco-pruebas-calidad.md](docs/plan-banco-pruebas-calidad.md) | Diseño y resultados del banco de pruebas |
| [docs/banco-pruebas-despliegue-presupuesto.md](docs/banco-pruebas-despliegue-presupuesto.md) | Costos medidos y presupuesto |
| [docs/retiro-recursos.md](docs/retiro-recursos.md) | Cómo borrar todo lo desplegado |

## Versión en AWS (región us-east-2)

```mermaid
flowchart LR
  U[Usuario] --> W[Panel en Amplify]
  W -->|login| C[Cognito]
  W -->|JWT| A[API Gateway]
  A --> L[Lambda silencio-cero-api]
  L --> S[(S3: ejecuciones e informes)]
  L --> D[(DynamoDB: estados y cupos)]
  L --> B[Bedrock: investigación con herramienta]
```

- **Panel:** `https://main.d2czy28tdv2sn5.amplifyapp.com` (cada evaluador crea su propia cuenta de Cognito desde el panel; el repositorio no contiene credenciales).
- **Infraestructura:** `infra/storage.json` (S3 y DynamoDB) e `infra/skeleton.yaml` (Cognito, API HTTP con autorizador JWT, Lambda y permisos mínimos). Parámetros: nombre del bucket, de la tabla y clave del zip de código.
- **Flujo:** `POST /api/runs` evalúa el lote en la Lambda y lo guarda en S3. `POST /api/jobs` crea una investigación idempotente; una segunda invocación asíncrona consulta Bedrock, guarda el informe en S3 y actualiza el estado con escrituras condicionales. Si el modelo principal falla, usa uno de respaldo.
- **Límites:** 5 peticiones por segundo, 50 experimentos y 20 investigaciones por usuario y día, tres pasos de herramienta por investigación y un reintento manual.
- **Seguridad:** el inicio de sesión usa el login administrado de Cognito con PKCE (el panel no maneja contraseñas; ver [docs/operacion-y-alertas.md](docs/operacion-y-alertas.md)); el navegador no recibe credenciales AWS; cada usuario solo ve sus ejecuciones; el bucket es privado y exige TLS.
- **Límites conocidos:** los controles detectan señales conocidas y no garantizan ausencia de errores; las hipótesis de la IA no están confirmadas; la API acepta solo `application/json`.
- **Retiro de recursos:** ver [docs/retiro-recursos.md](docs/retiro-recursos.md).

## Ejecutar el laboratorio local

Requiere Python 3.10 o superior. Desde esta carpeta:

```powershell
python -m silencio.web
```

Abrir http://127.0.0.1:8000. Ejecutar primero el escenario limpio para publicar una referencia y después probar pérdida de registros o cambio de escala. La vista compara la referencia, el lote evaluado y la mediana del último lote aprobado. Las ejecuciones e investigaciones se almacenan en SQLite en `data/runtime/`, que está excluido de Git.

El servidor escucha únicamente en la computadora local y no incorpora autenticación. No está preparado para exposición pública ni sustituye la autenticación con Cognito prevista para AWS.

## Banco de pruebas de calidad

El selector principal también incluye simulaciones de errores comunes: IDs duplicados, combustible ausente, categoría inesperada, cambio de nombre de una columna y precio incorrecto desde la fuente. La descripción de cada escenario indica si el control actual puede pasarlo por alto. Son copias de la muestra; una ejecución aprobada actualiza el último lote publicado de la demo, incluso cuando representa un punto ciego. Los controles no garantizan que la fuente sea correcta.

Mide qué detectan los controles con 45 casos reproducibles (errores, cambios válidos y puntos ciegos conocidos), sobre copias y sin IA:

```powershell
python -m silencio.bench
```

Con la política de la demo detecta 25 de 25 errores etiquetados y no bloquea ninguno de los 12 cambios válidos; ocho puntos ciegos quedan a la vista (pérdida bajo el umbral de cobertura, error que ya viene en la fuente, categoría inesperada, precios negativos, precios atípicos, año imposible, mayúsculas que rompen las categorías y texto con codificación corrupta). Los errores comunes que sí detecta incluyen precios en cero, con coma decimal o símbolo de moneda, redondeados, IDs mal convertidos, nulos en campos requeridos y doble carga. Son resultados sobre simulaciones, no sobre producción. El panel local incluye la sección «Banco de pruebas» para ejecutarlo, importar y exportar catálogos y ver el efecto de cambiar la cobertura mínima. También está desplegado en AWS (misma sección del panel, con límite de 20 ejecuciones por usuario y día): ver [docs/banco-pruebas-despliegue-presupuesto.md](docs/banco-pruebas-despliegue-presupuesto.md).

## Operación (Windows)

- `scripts\doctor.ps1`: diagnostica CLI, sesión, cuenta, región y recursos (solo lectura).
- `scripts\check-preview.ps1`: comprueba el panel, la configuración, el rechazo sin token y CORS sin crear ejecuciones.
- `infra/alarms.yaml`: alarmas de errores de Lambda, limitaciones y 5xx de la API. Detalle, costos y procedimiento en [docs/operacion-y-alertas.md](docs/operacion-y-alertas.md).

## Datos de demostración

`data/autos.csv` proviene de `MODULO2/airflow-docker/data/transformed_autos_data.csv` del proyecto de estudio de autos. Contiene 961 filas y no incluye el identificador original. El servicio asigna IDs según la posición de cada fila dentro de esta copia para comparar la fuente y la salida en el laboratorio. Esos IDs no sirven para seguir avisos entre capturas distintas. La fecha exacta de extracción del archivo no está verificada.

El experimento altera una copia del resultado y conserva la muestra fuente. La señal de cambio de mediana es informativa. Los controles de cobertura, IDs, campos obligatorios y contradicción con la fuente son bloqueantes. Una ausencia de alertas no garantiza que los datos estén libres de errores.

## Validar otros conjuntos

La interfaz de línea de comandos admite un CSV con encabezados únicos o un JSON con una lista de objetos. Cada conjunto debe tener los campos configurados y los identificadores deben corresponder entre fuente y salida. El límite inicial es 5 MB y 5.000 registros por archivo.

```powershell
python -m silencio fuente.csv resultado.csv --policy data/policy.json
```

El contrato de ejemplo configura `id`, `price` y `fuel`. Para otro conjunto, crear un JSON con los mismos parámetros y los nombres adecuados. El comando devuelve JSON en pantalla y código 0 si se aprueba, 1 si se retiene y 2 para un error de entrada. El adaptador puede usarse desde una tarea de Airflow que decida si continúa la publicación.

## Extraer una muestra actual

El scraper opcional consulta NeoAuto y escribe una lista JSON compatible con el contrato. La ruta de salida debe tener una carpeta existente.

```powershell
New-Item -ItemType Directory -Force data/runtime
python -m silencio.scraper --pages 1 --output data/runtime/neoauto.json
python -m silencio data/runtime/neoauto.json data/runtime/neoauto.json --policy data/policy.json
```

La última orden comprueba que el archivo se puede validar. La fuente y la salida son idénticas en ese ejemplo. Para detectar alteraciones se necesitan dos archivos obtenidos en etapas distintas. El scraper pausa medio segundo entre páginas y por defecto limita la consulta a tres. Una consulta real de una página el 12 de diciembre de 2026 devolvió 22 avisos. Los datos y la estructura del sitio pueden cambiar.

Para controlar frescura, agregar `timestamp_field` y `max_age_hours` a la política. El motor usa la fecha válida más reciente del lote, en formato ISO 8601 con zona horaria, y retiene el lote si no hay fechas válidas, si la más reciente supera el límite o si está en el futuro. La muestra histórica no activa este control porque no conserva la fecha de extracción.

## Investigador local con Ollama

El panel usa Ollama por defecto y consulta el servidor local en `127.0.0.1:11434`. Iniciar Ollama y tener instalado `qwen3.5:9b`; para elegir otro modelo compatible con herramientas, configurar `$env:OLLAMA_MODEL = 'nombre-del-modelo'` antes de iniciar el servidor. La primera respuesta puede tardar mientras se carga el modelo. El agente recibe los controles y métricas de la ejecución, debe consultar la herramienta de evidencia y registra sus pasos; sus explicaciones son hipótesis que requieren revisión humana. Si Ollama no responde, la evidencia sigue disponible.

Ollama y Bedrock reciben el mismo contrato de evidencia y las mismas instrucciones: las métricas por grupo son medianas y las posibles causas son hipótesis. El panel advierte si el proveedor indica que la respuesta quedó incompleta. El texto generado aún puede equivocarse, por lo que debe contrastarse con los controles; el resultado local no garantiza idéntico comportamiento con Bedrock.

## Investigador Bedrock

El botón del panel mantiene Bedrock desactivado por defecto. Tras cerrar el presupuesto y configurar credenciales y permisos AWS, instalar `boto3` y activar explícitamente la integración en la sesión local:

```powershell
pip install boto3
$env:AWS_REGION = 'us-east-2'
$env:SILENCIO_LLM = 'bedrock'
$env:SILENCIO_ENABLE_BEDROCK = '1'
python -m silencio.web
```

El perfil predeterminado es `us.amazon.nova-micro-v1:0` y se puede cambiar con `BEDROCK_MODEL_ID`. El agente consulta la herramienta de lectura `obtener_evidencia`, conserva sus pasos y limita la investigación a tres llamadas al modelo. Una solicitud real puede consumir créditos y requiere permisos y acceso al modelo. Esto describe solo el modo local opcional: sus pruebas automáticas usan una respuesta simulada para no consumir créditos. La versión desplegada en AWS sí invoca Bedrock desde la Lambda (ver «Versión en AWS» y el paso 3 de «Cómo evaluarlo en unos minutos»).

## Verificación

```powershell
python -m unittest discover -s tests -v
```

Estas limitaciones corresponden al **laboratorio local** (`127.0.0.1`), no a la versión en AWS: el servidor local no tiene autenticación ni controles de acceso por usuario, y su publicación es global para el proceso, así que no aísla a los jueces y solo está pensado para una demostración en una computadora. La demo para evaluar es la desplegada en AWS (ver «Cómo evaluarlo en unos minutos» y «Versión en AWS»), que usa Cognito, separa las ejecuciones por usuario e investiga con Bedrock.
