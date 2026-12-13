# Arquitectura y flujos

Los diagramas están en Mermaid y se ven directamente en GitHub. Describen la versión desplegada en AWS (región us-east-2); el laboratorio local usa el mismo motor con SQLite y un servidor propio.

## 1. Arquitectura por capas

```mermaid
flowchart TB
  subgraph Usuario
    J["Persona que evalúa<br/>(navegador)"]
  end
  subgraph Presentacion["Presentación"]
    AMP["AWS Amplify<br/>panel estático"]
  end
  subgraph Identidad
    COG["Amazon Cognito<br/>login administrado + PKCE"]
    PRE["Lambda de pre-registro<br/>confirma altas"]
  end
  subgraph Acceso
    APIGW["API Gateway HTTP<br/>autorizador JWT, 5 req/s"]
  end
  subgraph Logica["Lógica"]
    L["AWS Lambda silencio-cero-api<br/>motor de controles, panel y worker"]
  end
  subgraph Datos
    S3[("Amazon S3<br/>ejecuciones e informes")]
    DDB[("Amazon DynamoDB<br/>estados y cupos")]
  end
  subgraph IA
    BR["Amazon Bedrock<br/>Claude Haiku 4.5, respaldo Nova Lite"]
  end
  subgraph Operacion["Operación"]
    CW["CloudWatch<br/>logs y alarmas"]
    SNS["Amazon SNS<br/>avisos"]
    CFN["CloudFormation<br/>infraestructura como código"]
  end
  J --> AMP
  J <--> COG
  COG --> PRE
  J -->|"JWT en cada petición"| APIGW
  APIGW --> L
  L --> S3
  L --> DDB
  L --> BR
  L -.->|"invocación asíncrona a sí misma"| L
  L --> CW
  CW --> SNS
  CFN -.->|"crea y actualiza"| APIGW
  CFN -.-> L
  CFN -.-> COG
  CFN -.-> CW
```

## 2. Casos de uso

```mermaid
flowchart LR
  P(["Persona usuaria<br/>o juez"])
  A(["Administrador"])
  E(["Equipo de datos<br/>(línea de comandos)"])
  P --> U1["Simular un error<br/>sobre una copia"]
  P --> U2["Ver qué control retuvo el lote<br/>y con qué valores"]
  P --> U3["Investigar con IA<br/>hipótesis y próximos pasos"]
  P --> U4["Anotar la resolución<br/>de un lote retenido"]
  P --> U5["Ejecutar el banco de pruebas<br/>y ver los puntos ciegos"]
  P --> U6["Registrarse e iniciar sesión"]
  A --> U7["Cerrar o abrir el registro<br/>(parámetro AllowSignUp)"]
  A --> U8["Vigilar alarmas y costos"]
  A --> U9["Retirar los recursos"]
  E --> U10["Validar un lote propio<br/>con una política JSON"]
  E --> U11["Usar el código de salida<br/>en una tarea de Airflow"]
```

## 3. Evaluación de un lote y decisión de publicación

```mermaid
flowchart TD
  A["Llega el lote y su fuente"] --> B["Calcular métricas<br/>registros, mediana, medianas por grupo"]
  B --> C["Aplicar los controles"]
  C --> C1["Cobertura de identificadores"]
  C --> C2["Identificadores únicos y presentes"]
  C --> C3["Campos obligatorios y números válidos"]
  C --> C4["Contradicción con la fuente"]
  C --> C5["Frescura, si está configurada"]
  C --> C6["Cambio de mediana, solo advierte"]
  C1 --> D{"¿Algún control<br/>bloqueante incumplido?"}
  C2 --> D
  C3 --> D
  C4 --> D
  C5 --> D
  C6 --> D
  D -->|"Sí"| E["Estado retenido<br/>se guarda la evidencia"]
  D -->|"No"| F["Estado aprobado"]
  E --> G["La publicación anterior se conserva"]
  F --> H["Pasa a ser el último publicado"]
  E --> I["Se puede investigar con IA<br/>y anotar la resolución"]
```

## 4. Investigación con IA (asíncrona)

```mermaid
sequenceDiagram
  actor U as Persona usuaria
  participant P as Panel
  participant A as API y Lambda
  participant D as DynamoDB
  participant W as Lambda worker
  participant S as S3
  participant B as Bedrock
  U->>P: Investigar con IA
  P->>A: POST /api/jobs con run_id y JWT
  A->>D: cupo diario, crear investigación (escritura condicional)
  A->>W: invocación asíncrona
  A-->>P: 202 pendiente
  W->>D: tomar concesión de 180 s (condicional)
  W->>S: leer la ejecución del usuario
  loop hasta 3 pasos de herramienta
    W->>B: preguntar con la herramienta obtener_evidencia
    B-->>W: pide la evidencia
    W-->>B: cifras y lectura calculadas por el motor
  end
  B-->>W: hechos, hipótesis y próximo paso
  W->>S: guardar el informe (ruta única por intento)
  W->>D: marcar completado (si la concesión sigue vigente)
  loop cada 5 s
    P->>A: GET /api/jobs/id
    A-->>P: estado y, al terminar, el informe
  end
  Note over W,D: Si la concesión vence, el estado pasa a fallido<br/>y la persona puede reintentar una vez
```

## 5. Registro e inicio de sesión (PKCE)

```mermaid
sequenceDiagram
  actor U as Persona usuaria
  participant P as Panel
  participant C as Cognito (login administrado)
  participant R as Lambda de pre-registro
  participant A as API Gateway
  U->>P: Entrar con Cognito
  P->>P: generar verificador y state aleatorios
  P->>C: autorizar con code_challenge S256
  alt No tiene cuenta
    U->>C: Create an account
    C->>R: pre-registro
    R-->>C: confirmar al instante
  end
  U->>C: usuario y contraseña (nunca pasan por el panel)
  C-->>P: código de un solo uso y state
  P->>P: comprobar state y borrar el código de la barra
  P->>C: canjear el código con el verificador
  C-->>P: tokens
  P->>A: peticiones con el IdToken
  A->>A: validar firma, emisor, audiencia y caducidad
```

## 6. Banco de pruebas

```mermaid
flowchart LR
  CAT["Catálogo versionado<br/>45 casos"] --> VAL["Validar formato<br/>campos, tamaño, parámetros"]
  VAL --> GEN["Generar cada caso<br/>sobre copias, con semilla"]
  GEN --> EVAL["Evaluar con la política vigente"]
  EVAL --> CMP{"¿Coincide con lo esperado?"}
  CMP -->|"Error detectado"| OK1["Detectado"]
  CMP -->|"Cambio válido aprobado"| OK2["Aprobado"]
  CMP -->|"Punto ciego"| G["Pasa sin señal<br/>con su explicación"]
  CMP -->|"Error no detectado o bloqueo incorrecto"| BAD["Fallo del control"]
  OK1 --> SUM["Resumen: detecciones,<br/>falsos positivos, puntos ciegos"]
  OK2 --> SUM
  G --> SUM
  BAD --> SUM
  SUM --> HIS["Comparar con la corrida anterior<br/>al cambiar la política"]
```

## 7. Límites de consumo

```mermaid
flowchart TD
  R["Petición a la API"] --> T{"¿Más de 5 por segundo?"}
  T -->|"Sí"| X1["429 de API Gateway"]
  T -->|"No"| J{"¿JWT válido?"}
  J -->|"No"| X2["401"]
  J -->|"Sí"| Q1{"¿Cupo diario del usuario?<br/>50 experimentos, 20 investigaciones, 20 bancos"}
  Q1 -->|"Agotado"| X3["429"]
  Q1 -->|"Hay"| Q2{"¿Tope global diario?<br/>1000, 200 y 300"}
  Q2 -->|"Agotado"| X3
  Q2 -->|"Hay"| OKK["Se atiende la petición"]
```

## 8. Datos almacenados

| Dónde | Clave | Contenido |
| --- | --- | --- |
| S3 | `runs/<usuario>/<run_id>.json` | Resultado de un experimento: métricas, hallazgos, comparación y, si se anotó, la resolución |
| S3 | `investigations/<hash del usuario>/<id>/<intento>.json` | Informe de una investigación; una ruta nueva por intento |
| S3 | `bench/<usuario>/last.json` | Última corrida del banco de pruebas de ese usuario |
| S3 | `code/` | Código empaquetado de la Lambda; no es accesible para ella |
| DynamoDB | `USER#<hash>` y `INV#<id>` | Estado de la investigación: pendiente, en proceso, completada, parcial o fallida; concesión y recuperaciones |
| DynamoDB | `USER#<hash>` y `QUOTA#<nombre>#<día>` | Contador diario por usuario (y `GLOBAL` para el tope global); caduca solo |

El identificador de una investigación se deriva del `run_id`, así que pedirla varias veces, aunque sea a la vez, produce una sola.

## 9. Despliegue y operación

```mermaid
flowchart LR
  REPO["Repositorio"] --> ZIPC["Empaquetar código<br/>y subirlo a S3"]
  REPO --> ZIPW["Empaquetar el panel"]
  ZIPC --> CFN["CloudFormation<br/>skeleton.yaml"]
  CFN --> LAM["Lambda, API, Cognito"]
  ZIPW --> AMP["Amplify<br/>carga manual de un zip"]
  REPO --> STO["CloudFormation<br/>storage.json"]
  STO --> DAT["S3 y DynamoDB"]
  REPO --> ALM["CloudFormation<br/>alarms.yaml"]
  ALM --> WATCH["Alarmas: errores, limitaciones y 5xx"]
  OPS["scripts/doctor.ps1<br/>scripts/check-preview.ps1"] -.->|"comprueban"| LAM
  OPS -.-> AMP
```
