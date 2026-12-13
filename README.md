# SILENCIO CERO

Herramienta para investigar errores silenciosos en conjuntos de datos y evitar la publicación de lotes sospechosos. El primer caso de demostración utiliza avisos de autos usados.

La ampliación planificada para probar los controles con errores y cambios legítimos se describe en [docs/plan-banco-pruebas-calidad.md](docs/plan-banco-pruebas-calidad.md). Sus funcionalidades nuevas todavía no están implementadas.

Los datos de ejemplo proceden del proyecto de estudio de autos (ver más abajo). Se puede ejecutar en local o en AWS.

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

- **Panel:** `https://main.d2czy28tdv2sn5.amplifyapp.com` (acceso con cuenta de Cognito; las credenciales de demo se entregan fuera de Git).
- **Infraestructura:** `infra/storage.json` (S3 y DynamoDB) e `infra/skeleton.yaml` (Cognito, API HTTP con autorizador JWT, Lambda y permisos mínimos). Parámetros: nombre del bucket, de la tabla y clave del zip de código.
- **Flujo:** `POST /api/runs` evalúa el lote en la Lambda y lo guarda en S3. `POST /api/jobs` crea una investigación idempotente; una segunda invocación asíncrona consulta Bedrock, guarda el informe en S3 y actualiza el estado con escrituras condicionales. Si el modelo principal falla, usa uno de respaldo.
- **Límites:** 5 peticiones por segundo, 50 experimentos y 20 investigaciones por usuario y día, tres pasos de herramienta por investigación y un reintento manual.
- **Seguridad:** el inicio de sesión usa el login administrado de Cognito con PKCE (el panel no maneja contraseñas; ver [docs/operacion-y-alertas.md](docs/operacion-y-alertas.md)); el navegador no recibe credenciales AWS; cada usuario solo ve sus ejecuciones; el bucket es privado y exige TLS.
- **Límites conocidos:** los controles detectan señales conocidas y no garantizan ausencia de errores; las hipótesis de la IA no están confirmadas; la API acepta solo `application/json`.
- **Retiro de recursos:** ver [docs/retiro-recursos.md](docs/retiro-recursos.md). **Guion del video:** [docs/guion-video.md](docs/guion-video.md).

## Ejecutar el laboratorio local

Requiere Python 3.10 o superior. Desde esta carpeta:

```powershell
python -m silencio.web
```

Abrir http://127.0.0.1:8000. Ejecutar primero el escenario limpio para publicar una referencia y después probar pérdida de registros o cambio de escala. La vista compara la referencia, el lote evaluado y la mediana del último lote aprobado. Las ejecuciones e investigaciones se almacenan en SQLite en `data/runtime/`, que está excluido de Git.

El servidor escucha únicamente en la computadora local y no incorpora autenticación. No está preparado para exposición pública ni sustituye la autenticación con Cognito prevista para AWS.

## Banco de pruebas de calidad

El selector principal también incluye simulaciones inspiradas en *Fundamentos de ingeniería de datos*: IDs duplicados, combustible ausente, categoría inesperada, cambio de nombre de una columna y precio incorrecto desde la fuente. La descripción de cada escenario indica la referencia y si el control actual puede pasarlo por alto. Son copias de la muestra; una ejecución aprobada actualiza el último lote publicado de la demo, incluso cuando representa un punto ciego. Los controles no garantizan que la fuente sea correcta.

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

El perfil predeterminado es `us.amazon.nova-micro-v1:0` y se puede cambiar con `BEDROCK_MODEL_ID`. El agente consulta la herramienta de lectura `obtener_evidencia`, conserva sus pasos y limita la investigación a tres llamadas al modelo. Una solicitud real puede consumir créditos y requiere permisos y acceso al modelo. La integración se verificó con una respuesta simulada, sin invocar Bedrock real.

## Verificación

```powershell
python -m unittest discover -s tests -v
```

El proyecto aún necesita infraestructura AWS, autenticación Cognito, controles de acceso por usuario, aislamiento de publicaciones entre jueces y validación real de Bedrock antes de una demo pública. La publicación local es global para el proceso y solo está pensada para una demostración en esta computadora.
