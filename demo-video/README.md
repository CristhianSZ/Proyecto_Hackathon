# Grabación de SILENCIO CERO

## Versión con evidencia de AWS

La edición `output/silencio-cero-banco-aws.mp4` añade una grabación real del banco local a la versión AWS. Los 17 errores evaluados para detección y los tres puntos ciegos son categorías distintas de la batería simulada. Para regenerar la toma, iniciar `python serve-demo.py` y ejecutar `node record-banco.mjs`; luego `python preparar_storyboard_banco.py`, renderizar `storyboard-banco.json` y mezclar con `mix_narracion.py`. `python narracion_banco.py` envía el texto de la locución a Microsoft Edge TTS. El navegador usado es Microsoft Edge mediante Playwright.

`output/silencio-cero-demo-aws.mp4` incorpora capturas reales del formulario vacío, el panel autenticado desplegado, una investigación con IA y recursos de CloudFormation, junto con un diagrama de arquitectura. La contraseña y su escritura no se muestran. Las escenas marcadas «Ensayo local» proceden de la aplicación local; las capturas de AWS son imágenes, no una grabación continua de la sesión. La consulta real a Bedrock puede consumir créditos.

Para reconstruir esta versión, se necesitan la grabación y las voces locales indicadas abajo, y capturas propias en `diagnostics/` con los nombres usados por `storyboard-aws.json`. Obtenerlas desde una sesión autorizada, sin incluir credenciales ni datos sensibles. Después ejecutar desde esta carpeta:

1. `python arquitectura_aws.py` y `python narracion_aws.py`. La voz sintética envía el texto del guion a Microsoft Edge TTS.
2. `python preparar_storyboard_aws.py` y validar `storyboard-aws.json` con la skill.
3. `python render_video.py storyboard-aws.json --output output/base-aws.mp4 --ffmpeg <ruta-ffmpeg> --preset ultrafast`.
4. `python mix_narracion.py --storyboard storyboard-aws.json --video output/base-aws.mp4 --output output/silencio-cero-demo-aws.mp4 --ffmpeg <ruta-ffmpeg> --ffprobe <ruta-ffprobe>` y validar el resultado con la skill.

Las capturas y los videos están excluidos de Git; el guion y los scripts se conservan para facilitar su regeneración. Revisar el video antes de publicarlo.

## Versión local narrada

Este proyecto registra la interfaz local real con una base SQLite separada en `diagnostics/`. La versión narrada muestra una investigación real de Bedrock desde el entorno local, usa voz sintética de Microsoft Edge TTS en español de Argentina y subtítulos en español. La toma no demuestra por sí sola el despliegue AWS del panel. Consultar Bedrock puede consumir créditos; generar la voz envía el guion al servicio de Microsoft.

1. Instalar Node, Python, Playwright/Chromium y FFmpeg/FFprobe.
2. Para reproducir la investigación, instalar `boto3` y configurar credenciales y permisos AWS sin guardarlos en el repositorio. Desde la raíz configurar `SILENCIO_LLM=bedrock`, `SILENCIO_ENABLE_BEDROCK=1`, `AWS_REGION=us-east-2` y el `BEDROCK_MODEL_ID` aprobado, luego ejecutar `python demo-video/serve-demo.py`. El caso usa la muestra del proyecto.
3. En esta carpeta ejecutar `npm install`, `npx playwright install chromium` y `npm run record`.
4. Con la skill instalada, generar el storyboard con `python <skill>/scripts/create_storyboard.py --markers recording-markers.json` y validar con `python <skill>/scripts/validate_storyboard.py --require-media --require-markers`.
5. Renderizar con `python render_video.py --ffmpeg <ruta-ffmpeg>`. Instalar `edge-tts`, generar clips con `python narracion.py` y combinarlos con `python mix_narracion.py --ffmpeg <ruta-ffmpeg> --ffprobe <ruta-ffprobe>`. Validar `output/silencio-cero-narrado.mp4` con `python <skill>/scripts/validate_video.py output/silencio-cero-narrado.mp4 --storyboard storyboard.json --ffmpeg <ruta-ffmpeg> --ffprobe <ruta-ffprobe>`.

Revisar visualmente la hoja de contacto, las hipótesis y el video antes de compartirlo. La última escena ejecuta un lote limpio nuevo: no afirma haber reparado el lote anterior. La grabación es local y no prueba el despliegue AWS. El audio sintético puede sustituirse por una narración propia antes de presentar.
