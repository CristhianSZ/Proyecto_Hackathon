# Grabación de SILENCIO CERO

Este proyecto registra la interfaz local real con una base SQLite separada en `diagnostics/`. La versión narrada muestra una investigación real de Bedrock desde el entorno local, usa voz sintética de Microsoft Edge TTS en español de Argentina y subtítulos en español. La toma no demuestra por sí sola el despliegue AWS del panel. Consultar Bedrock puede consumir créditos; generar la voz envía el guion al servicio de Microsoft.

1. Instalar Node, Python, Playwright/Chromium y FFmpeg/FFprobe.
2. Para reproducir la investigación, instalar `boto3` y configurar credenciales y permisos AWS sin guardarlos en el repositorio. Desde la raíz configurar `SILENCIO_LLM=bedrock`, `SILENCIO_ENABLE_BEDROCK=1`, `AWS_REGION=us-east-2` y el `BEDROCK_MODEL_ID` aprobado, luego ejecutar `python demo-video/serve-demo.py`. El caso usa la muestra del proyecto.
3. En esta carpeta ejecutar `npm install`, `npx playwright install chromium` y `npm run record`.
4. Con la skill instalada, generar el storyboard con `python <skill>/scripts/create_storyboard.py --markers recording-markers.json` y validar con `python <skill>/scripts/validate_storyboard.py --require-media --require-markers`.
5. Renderizar con `python render_video.py --ffmpeg <ruta-ffmpeg>`. Instalar `edge-tts`, generar clips con `python narracion.py` y combinarlos con `python mix_narracion.py --ffmpeg <ruta-ffmpeg> --ffprobe <ruta-ffprobe>`. Validar `output/silencio-cero-narrado.mp4` con `python <skill>/scripts/validate_video.py output/silencio-cero-narrado.mp4 --storyboard storyboard.json --ffmpeg <ruta-ffmpeg> --ffprobe <ruta-ffprobe>`.

Revisar visualmente la hoja de contacto, las hipótesis y el video antes de compartirlo. La última escena ejecuta un lote limpio nuevo: no afirma haber reparado el lote anterior. La grabación es local y no prueba el despliegue AWS. El audio sintético puede sustituirse por una narración propia antes de presentar.
