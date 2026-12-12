# Preparación local de infraestructura AWS

`infra/storage.json` describe únicamente almacenamiento de base. No crea recursos por sí mismo y no es una aplicación desplegable completa. Define un bucket S3 privado cifrado, versionado y con bloqueo de acceso público; su política deniega el acceso sin TLS. El prefijo `async-failures/` tiene una regla de 30 días, incluidas versiones no actuales. Las referencias y otros lotes no caducan automáticamente; antes de habilitar reglas adicionales hay que decidir sus períodos. S3 puede conservar marcadores de borrado y las reglas de ciclo de vida no son una garantía de eliminación inmediata.

La tabla DynamoDB usa capacidad bajo demanda, cifrado y TTL opcional `expires_at` para registros temporales. TTL es asíncrono: no sirve como control de acceso ni para considerar vencido un trabajo sin comprobar su fecha en la aplicación. Las claves `pk` y `sk` son la estructura física, no constituyen por sí solas aislamiento entre usuarios. Antes de desplegar es necesario implementar autorización, transacciones, políticas IAM, API, investigador asíncrono y el flujo de publicación, además de configurar las retenciones apropiadas.

Los dos recursos de datos se conservan al eliminar o sustituir el stack. Esto evita pérdida accidental pero puede dejar almacenamiento con cargos; su limpieza debe planificarse después de conservar lo necesario.

El adaptador `silencio.aws.objects.load_s3_records` recibe un cliente S3 y lee un objeto CSV/JSON con el mismo límite local. No decide qué bucket o clave puede consultar un usuario: ese permiso debe aplicarse antes de llamarlo y mediante IAM. Las pruebas usan clientes simulados y no prueban permisos, S3 real ni despliegue.

`silencio.aws.investigation_store.InvestigationStore` prepara creación idempotente por usuario e investigación, lectura consistente y concesiones condicionales para que un intento vencido no sobreescriba otro. Requiere que el llamador obtenga la identidad del autorizador y compruebe el acceso al lote. Todavía no implementa despacho a Lambda, recuperación de trabajos atascados, autorización ni gestión de informes en S3. Las operaciones se verificaron con una tabla simulada; hay que probar las expresiones y errores con DynamoDB real o un emulador antes del despliegue.

El JSON se puede analizar localmente sin credenciales. Validación de esquema CloudFormation con cfn-lint, revisión de seguridad con cfn-guard y validación específica de la cuenta siguen pendientes si esas herramientas no están disponibles. No se ha desplegado ninguna infraestructura.
