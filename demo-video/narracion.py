"""Genera narración en español desde el guion, usando Microsoft Edge TTS.

El texto de las escenas se envía al servicio externo de voz. No incluir secretos.
"""
import asyncio
from pathlib import Path
import edge_tts

VOICE = "es-AR-ElenaNeural"
LINES = {
    "inicio": "Un proceso de datos puede terminar bien y aun así entregar resultados incompletos. Silencio Cero ayuda a detectarlos antes de tomar decisiones.",
    "limpio": "Primero evaluamos un lote limpio. Los controles lo aprueban y el panel conserva su resultado como referencia publicada.",
    "perdida": "Ahora simulamos una pérdida de registros. La ejecución termina, pero faltan datos: el control detecta la caída y retiene el lote.",
    "evidencia": "La pantalla muestra la evidencia, el umbral y un primer paso de revisión. La mediana por sí sola no cuenta toda la historia.",
    "ia": "La investigación con inteligencia artificial consulta la evidencia y presenta hechos, hipótesis y próximos pasos. Las hipótesis requieren revisión humana.",
    "escala": "En otro experimento, la cantidad se mantiene, pero algunos precios contradicen la fuente. El lote vuelve a quedar retenido.",
    "legitimo": "También simulamos una variación legítima. Un cambio en los datos no siempre significa que exista un error.",
    "cierre": "Podemos evaluar un nuevo lote limpio. Los controles cubren señales conocidas; no garantizan detectar todos los errores.",
}


async def main():
    target = Path(__file__).resolve().parent / "diagnostics" / "voz"
    target.mkdir(parents=True, exist_ok=True)
    for key, text in LINES.items():
        await edge_tts.Communicate(text, VOICE, rate="+5%").save(str(target / (key + ".mp3")))
        print(f"Narración lista: {key}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
