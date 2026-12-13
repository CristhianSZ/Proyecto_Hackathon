# Pendiente para Codex: acceso a Claude Haiku 4.5 en Bedrock

**Contexto.** La Lambda `silencio-cero-api` usa `BEDROCK_MODEL_ID=us.anthropic.claude-haiku-4-5-20251001-v1:0` y, si falla, cae a `us.amazon.nova-lite-v1:0`. Hoy cae al respaldo porque la cuenta (terminada en 8720, región `us-east-2`) devuelve:

> Model use case details have not been submitted for this account. Fill out the Anthropic use case details form before using the model.

**Tarea.** Enviar el formulario de uso de Anthropic desde la consola de Amazon Bedrock (Model catalog / Model access) y comprobar que el modelo responde.

**Reglas.**
- El formulario pide datos reales de la persona o empresa (nombre de la organización, sitio web, caso de uso, aceptación de términos). **No inventar ni completar datos por cuenta propia**: pedirlos a Cristhian y usar solo lo que él indique. La aceptación de términos la confirma él.
- Eso exige un navegador con la sesión de la cuenta; no se hace por CLI.
- No guardar credenciales en Git.

**Comprobación (tras ~15 minutos de propagación).**

```
aws bedrock-runtime converse --region us-east-2 --model-id us.anthropic.claude-haiku-4-5-20251001-v1:0 --messages '[{"role":"user","content":[{"text":"di ok"}]}]' --inference-config '{"maxTokens":10}'
```

Si responde, ejecutar un experimento desde el panel y comprobar que el informe indica `model: us.anthropic.claude-haiku-4-5...`. No hace falta cambiar código ni infraestructura.

**Nota.** El límite de uso de Codex se restablece a las 8:00 p. m.; si hay que esperar, el sistema sigue funcionando con Nova Lite.
