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

## Login administrado de Cognito con PKCE (13 de diciembre de 2026)

El panel ya no pide la contraseña: el botón «Entrar con Cognito» redirige a la página de inicio de sesión que aloja Cognito (managed login) y vuelve con un código de un solo uso que el navegador canjea por tokens con PKCE (S256).

| Pieza | Detalle |
| --- | --- |
| Dominio | `silencio-cero-<cuenta>.auth.us-east-2.amazoncognito.com` (`AWS::Cognito::UserPoolDomain`, managed login versión 2) |
| Cliente | Flujo `code`, alcances `openid email`, un solo retorno permitido (`<URL del panel>/`), sin secreto, `PreventUserExistenceErrors` activo |
| Panel | `web/pkce.js` (verificador aleatorio, desafío SHA-256, URL de autorización, lectura de caducidad) y el bloque de autenticación de `web/app.js`; botón «Cerrar sesión» |
| API | Sin cambios: sigue validando el JWT (el IdToken, audiencia = cliente) y aislando por usuario |

Cómo funciona: se guardan en `sessionStorage` un verificador y un `state` aleatorios; al volver se comprueba que el `state` coincide, se borra el código de la barra de direcciones y se canjea con el verificador. Si el token vence, el panel pide iniciar sesión de nuevo (no usa el refresh token).

**Comprobado:** 4 pruebas de `pkce.js` con Node (vector de la RFC 7636, verificador aleatorio y seguro para URL, URL de autorización, caducidad); el endpoint de autorización lleva a la página de login con el origen del panel y rechaza con `redirect_mismatch` una redirección no registrada; el canje de un código falso devuelve `invalid_grant`; CORS del endpoint de token permite el origen del panel; `check-preview.ps1` verifica ahora el login administrado; el botón del panel redirige a la página de Cognito con `code_challenge_method=S256`.

**No comprobado todavía:** el recorrido completo con una cuenta real (escribir la contraseña en la página de Cognito, volver al panel y ver los datos), la expiración y el cierre de sesión con una sesión real. Requiere que lo pruebe una persona; ver «Siguiente paso».

**Límites conocidos**
- Cognito no rechaza una petición de autorización sin PKCE en un cliente público; el panel siempre la envía. La protección efectiva contra el robo del código es el verificador que solo conoce el navegador.
- El token se guarda en `sessionStorage` (como antes); un fallo de scripting entre sitios (XSS) podría leerlo. El panel construye el contenido con `textContent`.
- El panel solo lee la caducidad del token; la firma la verifica la API.
- El registro está abierto y confirma las cuentas al instante, sin correo (`AllowSignUp`); no hay recuperación de contraseña. Para volver a cuentas solo del administrador, desplegar con `AllowSignUp=false`.

**Respaldo y siguiente paso:** el formulario propio (`USER_PASSWORD_AUTH`) sigue activo. Para volver atrás basta publicar un `config.js` sin `domain`. Tras confirmar el login administrado con una cuenta real, conviene quitar `ALLOW_USER_PASSWORD_AUTH` del cliente (`infra/skeleton.yaml`) y retirar el formulario, y reemplazar la cuenta `juez-demo` por cuentas de juez nuevas.
