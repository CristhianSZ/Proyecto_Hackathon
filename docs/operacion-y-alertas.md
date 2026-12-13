# Operación: diagnóstico, comprobación de la preview y alertas

## Scripts (Windows, PowerShell)

| Script | Para qué | Cómo |
| --- | --- | --- |
| `scripts/doctor.ps1` (o `doctor.bat`) | Comprueba CLI, perfil, región, endpoint personalizado y sesión (STS); compara cuenta y región con las esperadas; con `-Resources` lee el estado del stack y de la Lambda (solo lectura); con `-Login` ofrece `aws login` solo si la sesión falta. | `.\scripts\doctor.ps1 -ExpectedAccount <id> -ExpectedRegion us-east-2 -Resources` |
| `scripts/check-preview.ps1` | Comprueba que el panel carga, que `config.js` apunta a la región esperada, que la API rechaza peticiones sin token y que CORS permite el origen del panel. No crea ejecuciones ni invoca Bedrock. | `.\scripts\check-preview.ps1 -PanelUrl https://main.d2czy28tdv2sn5.amplifyapp.com -ExpectedRegion us-east-2` |

- Ninguno imprime secretos: solo los cuatro últimos dígitos de la cuenta; el token opcional se lee de la variable `SC_ID_TOKEN` (no de un parámetro) y nunca se muestra.
- `doctor.ps1` distingue sesión ausente o vencida, falta de conexión, permisos insuficientes y recursos inexistentes. Una cuenta distinta o un `AWS_ENDPOINT_URL` (por ejemplo un emulador) se señalan de forma explícita.
- Con `SC_ID_TOKEN` definido, `check-preview.ps1` hace una lectura autenticada de solo lectura (`GET /api/overview`).
- Pruebas: `tests/test_scripts.py`, con una CLI simulada y un servidor local (solo Windows).

## Alarmas (CloudWatch + SNS)

Plantilla `infra/alarms.yaml`, stack `silencio-alarms` en `us-east-2`. Parámetros: `ApiId`, `FunctionName` y `AlertEmail` (opcional).

| Alarma | Señal | Umbral | Qué indica |
| --- | --- | --- | --- |
| `silencio-cero-lambda-errores` | `AWS/Lambda` `Errors` | ≥ 1 en 5 min | Una excepción no controlada o un tiempo agotado. Incluye los fallos del worker de investigaciones y las concesiones que vencen por tiempo. |
| `silencio-cero-lambda-limitada` | `AWS/Lambda` `Throttles` | ≥ 1 en 5 min | Se alcanzó la concurrencia de la cuenta (10). |
| `silencio-cero-api-5xx` | `AWS/ApiGateway` `5xx` | ≥ 1 en 5 min | La API devolvió un 5xx, incluido el 503 controlado de la Lambda (que **no** suma a `Errors`). |

- **Destinatario:** el correo se indica con `AlertEmail`. Sin él, las alarmas cambian de estado pero nadie recibe aviso; con él, AWS envía un mensaje de confirmación que hay que aceptar.
  `aws cloudformation deploy --region us-east-2 --stack-name silencio-alarms --template-file infra/alarms.yaml --parameter-overrides ApiId=<id> AlertEmail=<correo>`
- **Costo:** tres alarmas estándar, unos 0,30 USD al mes a la tarifa de referencia (0,10 USD por alarma), o 0 si entran en las 10 alarmas del nivel gratuito de la cuenta; SNS por correo es marginal. Verificar tarifas.
- **Atención:** al recibir un aviso, abrir los logs de `/aws/lambda/silencio-cero-api` (`aws logs tail`), identificar el `RequestId` del error, comprobar con `doctor.ps1 -Resources` y, si es un fallo de investigación, usar el reintento manual del panel (una vez).
- **Limitación:** una investigación que termina como `failed` por concesión vencida sin que la Lambda falle no genera alarma; se ve en el panel.
- **Prueba de la señal (13 de diciembre de 2026):** se invocó el worker con un identificador inválido. La métrica `Errors` registró 1 a las 09:39 (hora local) y `silencio-cero-lambda-errores` pasó de `OK` a `ALARM` a las 09:40:51, unos 3 minutos después del error. Después vuelve a `OK` sola. Las alarmas de limitación y de 5xx no se provocaron.
- **Retiro:** `aws cloudformation delete-stack --region us-east-2 --stack-name silencio-alarms`.
