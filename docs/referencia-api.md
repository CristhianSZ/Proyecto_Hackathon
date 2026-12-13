# Referencia de la API

Base: la URL de la API HTTP desplegada (`apiBase` en `config.js` del panel). Todas las rutas exigen `Authorization: <IdToken de Cognito>`; sin token o con un token inválido la respuesta es 401 (la genera API Gateway). Los cuerpos son JSON con `Content-Type: application/json`; cualquier otro tipo se rechaza. Los errores devuelven `{"error": "mensaje"}`.

Límites: 5 peticiones por segundo (ráfaga 10) en toda la API; cuerpo máximo de 10 KB (200 KB en `POST /api/bench`); cupos diarios por usuario y topes globales (ver [arquitectura-y-flujos.md](arquitectura-y-flujos.md#7-límites-de-consumo)).

## Ejecuciones

| Método y ruta | Descripción | Respuesta |
| --- | --- | --- |
| `GET /api/overview` | Resumen: métricas de la referencia, último lote aprobado y las 10 ejecuciones más recientes del usuario | 200 `{baseline, published, runs[{run_id, status, created}]}` |
| `POST /api/runs` | Ejecuta un experimento sobre una copia de la muestra. Cuerpo: `{"scenario": "clean\|missing\|price_scale", "percent": 0-100}` | 201 con la ejecución: `run_id`, `status` (`approved` o `retained`), `metrics`, `baseline`, `findings[]`, `comparison`, `created_at`, `investigations: []` |
| `GET /api/runs/{run_id}` | Una ejecución del usuario con sus investigaciones y su resolución | 200, o 404 si no existe o es de otro usuario |
| `POST /api/resolve/{run_id}` | Anota la resolución de un lote retenido. Cuerpo: `{"note": "1 a 2000 caracteres"}`. El lote sigue retenido | 200 con la ejecución; 400 si no está retenida o la nota es inválida |

Un hallazgo (`findings[]`) tiene `rule`, `observed`, `expected`, `blocking` y `examples`. Reglas: `coverage`, `identifiers`, `source_identifiers`, `unknown_identifiers`, `required_field`, `invalid_number`, `source_mismatch`, `freshness`, `median_change` (solo advierte) y `source_empty`.

## Investigaciones con IA

| Método y ruta | Descripción | Respuesta |
| --- | --- | --- |
| `POST /api/jobs` | Pide la investigación de una ejecución. Cuerpo: `{"run_id": "..."}`. Es idempotente: pedirla otra vez, aunque sea a la vez, devuelve la misma | 202 con el trabajo: `id`, `run_id`, `status`, `attempts`, `report`, `manual_retries`; 400 si la ejecución no tiene hallazgos; 404 si no existe; 429 sin cupo |
| `GET /api/jobs/{id}` | Estado del trabajo. `status`: `pending`, `processing`, `completed`, `partial` (respuesta cortada por el límite de generación) o `failed` | 200; 404 si no es del usuario |
| `GET /api/runs/{run_id}/job` | El trabajo de una ejecución, o `null` si no se pidió | 200 |
| `POST /api/jobs/{id}/retry` | Reintento manual de un trabajo fallido; se admite una sola vez | 202; 409 si no está fallido o ya se reintentó |

El informe (`report`) trae `status`, `text` (hechos, hipótesis y próximo paso), `steps` (consultas a la herramienta), `usage` (tokens), `model` y `provider`. Los hechos salen de cifras calculadas por el motor; las hipótesis no están confirmadas.

## Banco de pruebas

| Método y ruta | Descripción | Respuesta |
| --- | --- | --- |
| `GET /api/bench/catalog` | Catálogo incluido, versión 1, con el hash de la muestra | 200 |
| `POST /api/bench` | Ejecuta el banco. Cuerpo opcional: `{"catalog": {...}, "policy": {"min_coverage": 0-1, "max_null_fraction": 0-1, "max_median_change": 0-1}}` | 200 `{results[], summary, changes[], policy, sample_matches}`; 400 si el catálogo o la política no son válidos; 429 sin cupo |

Cada elemento de `results` tiene `id`, `description`, `gap` (por qué pasa un punto ciego), `kind` (`error`, `valid_change` o `blind_spot`), `expected`, `observed` (decisión, reglas bloqueantes, señales y comparabilidad) y `verdict`. `changes` lista los casos cuyo resultado cambió respecto de la corrida anterior del mismo usuario.

Formato de un catálogo propio: `{"version": 1, "cases": [{"id", "description", "gap", "transform", "params", "seed", "policy", "expect": {"decision": "approve\|retain", "kind", "rules", "comparable"}}]}`. Máximo 200 casos y 200 KB; solo JSON; sin filas de datos.

## Rutas heredadas

`POST /investigations`, `POST /investigations/{id}/retry` y `GET /investigations/{id}` son la primera versión de la API de investigaciones, con el identificador elegido por el cliente. El panel usa las rutas `/api/*`.

## Códigos de estado

| Código | Significado |
| --- | --- |
| 200, 201, 202 | Correcto, creado, aceptado (trabajo asíncrono) |
| 400 | Solicitud o parámetros inválidos |
| 401 | Falta el token o no es válido |
| 404 | No existe o pertenece a otro usuario |
| 409 | La operación no corresponde al estado actual |
| 429 | Demasiadas peticiones o cupo diario agotado |
| 503 | Servicio no disponible; se puede reintentar |

## Línea de comandos (sin nube)

```powershell
python -m silencio fuente.csv resultado.csv --policy data/policy.json
```

Código de salida 0 si el lote se aprueba, 1 si se retiene y 2 si la entrada es inválida: sirve para decidir en una tarea de Airflow si continúa la publicación.
