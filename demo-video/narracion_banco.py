"""Envía únicamente el guion de la toma del banco a Microsoft Edge TTS."""
import asyncio
from pathlib import Path
import edge_tts

text = ('En estas simulaciones detectamos diecisiete casos, sin bloquear diez cambios válidos. '
        'Tres puntos ciegos se cuentan aparte y no se detectaron.')
path = Path(__file__).resolve().parent / 'diagnostics' / 'voz' / 'banco-local.mp3'
path.parent.mkdir(parents=True, exist_ok=True)
asyncio.run(edge_tts.Communicate(text, 'es-AR-ElenaNeural', rate='+10%').save(str(path)))
