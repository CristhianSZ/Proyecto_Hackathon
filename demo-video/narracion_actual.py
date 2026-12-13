"""Narración de la versión actual; solo este guion se envía a Microsoft Edge TTS."""
import asyncio
from pathlib import Path
import edge_tts

LINES = {
    'banco-actual': 'El banco ejecuta cuarenta y cinco simulaciones. Detectó veinticinco errores y no bloqueó doce cambios válidos.',
    'limites-actual': 'Ocho errores conocidos pasaron sin señal. Por ejemplo, errores presentes en la fuente o categorías inesperadas. No son resultados de producción.',
    'login-actual': 'El acceso al panel de la nube utiliza el inicio de sesión administrado por Amazon Cognito.',
}
async def main():
    target = Path(__file__).resolve().parent / 'diagnostics' / 'voz'
    target.mkdir(parents=True, exist_ok=True)
    for key, text in LINES.items():
        await edge_tts.Communicate(text, 'es-AR-ElenaNeural', rate='+5%').save(str(target / (key + '.mp3')))
asyncio.run(main())
