# Grabación de SILENCIO CERO

Este proyecto registra la interfaz local real con una base SQLite separada en `diagnostics/`. El video es mudo y usa subtítulos en español. No muestra Bedrock: la investigación local con Ollama no se completó en el ensayo.

1. Instalar Node, Python, Playwright/Chromium y FFmpeg/FFprobe.
2. Desde la raíz de SILENCIO CERO ejecutar `python demo-video/serve-demo.py`.
3. En esta carpeta ejecutar `npm install`, `npx playwright install chromium` y `npm run record`.
4. Con la skill instalada, generar el storyboard con `python <skill>/scripts/create_storyboard.py --markers recording-markers.json` y validar con `python <skill>/scripts/validate_storyboard.py --require-media --require-markers`.
5. Renderizar con `python render_video.py --ffmpeg <ruta-ffmpeg>`, y validar con `python <skill>/scripts/validate_video.py output/product-demo.mp4 --ffmpeg <ruta-ffmpeg> --ffprobe <ruta-ffprobe>`.

Revisar visualmente la hoja de contacto y el video antes de compartirlo. La última escena ejecuta un lote limpio nuevo: no afirma haber reparado el lote anterior. La grabación es local y no prueba el despliegue AWS.
