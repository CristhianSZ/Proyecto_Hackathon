# Investigación asíncrona y presupuesto de referencia

Revisión: 12 de diciembre de 2026. Diseño para preparar la demo en Ohio (`us-east-2`); todavía no hay despliegue ni mediciones de Bedrock real. El presupuesto es una estimación operativa con límites explícitos, no un tope técnico ni una predicción de la factura.

**Estado actual:** las cifras de este documento son históricas y deben recalcularse antes de desplegar. El escenario siguiente considera dos intentos por investigación, pero el flujo local admite hasta cuatro incluyendo la recuperación manual. La arquitectura AWS y sus límites definitivos todavía no están conectados ni verificados. Las descripciones de esta sección expresan el diseño propuesto, no funcionalidades cloud ya desplegadas.

## Decisión

API Gateway HTTP valida el JWT de Cognito y llama a Lambda API. Esta verifica propietario y permisos, crea en DynamoDB una investigación con `investigation_id`, `run_id`, `owner`, versión y estado `pendiente`, e invoca asíncronamente una Lambda investigadora con un identificador, no con credenciales ni datos completos. Si la invocación es aceptada devuelve HTTP 202 y el identificador; el navegador consulta el estado cada 5 segundos, durante un máximo de 60 segundos, y después permite consultar o reintentar manualmente sin seguir sondeando. Consultas y resultados requieren autenticación y autorización por propietario; el administrador tiene acceso según su rol.

La Lambda investigadora obtiene la evidencia con permisos limitados, cambia condicionalmente el estado a `procesando`, invoca Bedrock con un máximo de tres llamadas y guarda el informe, procedencia, versión, pasos y uso en DynamoDB/S3. El motor determinista calcula cifras y decide la publicación; el modelo propone hipótesis y comprobaciones. Estados terminales: `completado`, `parcial` (salida truncada) y `fallido`. El fallo de IA nunca altera el estado del lote.

```mermaid
sequenceDiagram
  actor U as Juez
  participant W as Panel
  participant A as API Gateway y Lambda API
  participant D as DynamoDB
  participant L as Lambda investigadora
  participant B as Bedrock
  U->>W: Solicitar investigación
  W->>A: POST incidente + JWT + idempotencia
  A->>D: Crear registro pendiente condicional
  A->>L: Invocación asíncrona por identificador
  A-->>W: 202 + investigation_id
  loop Cada 5 s, máximo 60 s
    W->>A: GET estado + JWT
    A->>D: Leer y verificar propietario
    A-->>W: Estado y resultado si existe
  end
  L->>D: Adquirir ejecución y leer evidencia
  L->>B: Consultar modelo y herramienta
  B-->>L: Análisis y uso
  L->>D: Guardar resultado y estado condicional
```

**Fallos y repetición.** La clave de idempotencia pertenece al usuario y al incidente; reintentar la misma petición devuelve la misma investigación. El procesador usa una concesión con caducidad y escrituras condicionales, no ejecuta dos investigaciones a la vez para la misma clave y comprueba el estado antes de gastar tokens. La aceptación HTTP 202 de Lambda solo confirma el encolado. Si la invocación es rechazada, la API marca error; si se interrumpe entre guardar y encolar, el registro pendiente caduca y puede reintentarse. Se configura máximo un reintento por error de función y destino de fallo en un prefijo S3 privado con retención de 30 días; el panel identifica estados pendientes o procesando vencidos como fallidos mediante actualización condicional o ofrece reintento seguro. La concesión debe tener margen superior al timeout del worker y usar versión para impedir que un intento tardío sobrescriba otro. Eventos duplicados, expiraciones, fallos al escribir el destino y exceso de concurrencia se monitorean; el destino fallido por sí solo no corrige el estado. No se promete ejecución exactamente una vez. Una ejecución no exitosa puede haber consumido tokens.

**Contención de consumo.** Inicialmente: una investigación activa por usuario e incidente; concurrencia reservada del worker 3 (compartida entre usuarios), tiempo máximo 120 s, 512 MB y evento con antigüedad máxima 3600 s; una petición de reintento explícita tras resolución del estado. La cola gestionada por Lambda puede mantener trabajos en espera y no garantiza respuesta simultánea para diez jueces. Se muestra estado y tiempo de espera. La API limita solicitudes y evita sondeos cuando la pestaña está oculta o se supera el plazo. El presupuesto y los correos son alertas diferidas, no un límite duro.

**Trade-off.** La invocación asíncrona nativa reduce componentes y costo fijo para una demo pequeña. SQS con DLQ y procesamiento más controlable o Step Functions serían alternativas si se necesitan políticas de cola y observabilidad más complejas; no se suman al despliegue inicial. La API HTTP limita la espera de integración a 30 segundos, por eso no espera al modelo. Los trabajos de Lambda pueden reintentarse o duplicarse: https://docs.aws.amazon.com/lambda/latest/dg/invocation-async-error-handling.html ; cuotas HTTP: https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html.

## Supuestos y suplemento mensual conservador

El punto de partida son las estimaciones guardadas [normal USD 0,49](https://calculator.aws/#/estimate?id=cb0fa70906ad5e457c842d6feffa4d404a5a80b7) y [pico USD 4,45](https://calculator.aws/#/estimate?id=b36e1c422e5d17fd8f52d5f91be2a2f4045d62b1). Esas calculadoras **no incluyen este suplemento**, mezclan tratamientos de capa gratuita y no incluyen impuestos. Amplify Basic se estima en USD 0 dentro de sus cuotas; ver planificación principal. Los incrementos siguientes se calculan sin descontar cuota gratuita para evitar depender de su disponibilidad y se agregan por encima del cálculo base, aunque algunas invocaciones ya podrían estar incluidas en él.

| Hipótesis mensual | Normal | Pico |
|---|---:|---:|
| Investigaciones | 300 | 3.000 |
| Intentos de worker presupuestados, contando un reintento para cada una | 600 | 6.000 |
| Worker: 512 MB, 120 s por intento | 36.000 GB-s | 360.000 GB-s |
| POST + 12 GET de estado por investigación | 3.900 | 39.000 |
| API Lambda: 256 MB, 0,2 s por solicitud | 195 GB-s | 1.950 GB-s |
| Lambda adicional: duración y solicitudes, referencia Ohio x86 USD 0,0000166667/GB-s y USD 0,20/millón | USD 0,6042 | USD 6,0416 |
| API Gateway adicional, referencia USD 1/millón de solicitudes | USD 0,0039 | USD 0,039 |
| Tráfico adicional de respuestas, 1 / 2 GB redondeados a USD 0,09/GB, sin cuota | USD 0,09 | USD 0,18 |
| Reserva de planificación para DynamoDB, S3 de fallos y logs adicionales | USD 0,10 | USD 1,00 |
| Reserva Bedrock por duplicar llamadas de investigaciones fallidas | USD 0,00 | USD 1,26 |
| **Suplemento calculado** | **USD 0,7981** | **USD 8,5206** |
| **Total de referencia, redondeado hacia arriba** | **USD 1,29/mes** | **USD 12,98/mes** |

Las 1.800 llamadas del cálculo normal existente ya cubren 300 investigaciones × 3 llamadas × 2 intentos. El pico existente incluye 9.000 llamadas; la reserva añade otras 9.000 con los mismos precios y tokens, por USD 1,26. Se supone que cada reintento reproduce íntegramente las llamadas y que el tráfico promedio adicional por consulta no supera 50 KB; esto es una hipótesis, no una cota de tamaño implementada. El resultado de Lambda es un cálculo bruto adicional, no una actualización en la web de AWS Calculator. La reserva de DynamoDB/S3/logs es una asignación de seguridad, no una cotización validada de cada operación. Tarifas de referencia: https://aws.amazon.com/lambda/pricing/ y https://aws.amazon.com/api-gateway/pricing/.

No se agregan costos de recursos no elegidos como NAT Gateway, VPC endpoints, SQS o Step Functions. La reserva no cubre tráfico malicioso ilimitado, reintentos externos arbitrarios, volúmenes superiores, consumo ajeno a la cuenta ni cambios de precios. Los modelos, memoria, duración, número de peticiones y almacenamiento deben medirse y volver a estimarse antes de una exposición pública; no se asegura que una alerta llegue antes del gasto.

## Estado de cierre y preparación

- Estimación histórica para supuestos de dos intentos: normal USD 1,29 y pico USD 12,98 al mes. No incluye hasta cuatro intentos ni representa el presupuesto vigente, consumo neto de créditos o límite máximo de AWS.
- Plan Free y USD 139,98 de créditos estimados observados el 12 de diciembre; caducidad del plan el 12 de mayo de 2027 o antes si se agotan. Los créditos enumeran servicios elegibles; confirmar su aplicación a cargos reales en el primer ciclo.
- Budget de cuenta de USD 10/mes, sin detener recursos, con alertas reales por encima de USD 2, 5, 8 y 10 y previsión superior a USD 10. Un destinatario verificado en las cinco alertas; otro pendiente. Entrega real aún no comprobada. El pico conservador supera el umbral, lo cual produce aviso y requiere revisión, no autoriza automáticamente a gastar hasta un límite.
- Antes de desplegar: recalcular el presupuesto con los intentos y recursos definitivos; revisar saldo, uso, permisos de Bedrock/Cognito y plan de retirada. El presupuesto no está cerrado para la arquitectura actual. La prueba real de Bedrock y el despliegue aún no se han realizado.
