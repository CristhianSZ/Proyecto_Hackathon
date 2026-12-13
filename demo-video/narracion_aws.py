"""Genera las frases de AWS: el texto se envía a Microsoft Edge TTS."""
import asyncio
from pathlib import Path
import edge_tts

LINES = {
    "cloud-login": "El acceso al panel utiliza Amazon Cognito.",
    "cloud-panel": "En AWS, ejecutamos un experimento real y el lote sospechoso queda retenido.",
    "cloud-report": "Bedrock investiga la evidencia y propone hipótesis que requieren revisión.",
    "cloud-backend": "CloudFormation registra los recursos del backend.",
    "cloud-storage": "S3 y DynamoDB conservan datos y estados.",
    "cloud-identity": "Cognito administra las identidades del panel.",
    "cloud-architecture": "Amplify entrega el panel. Cognito autentica. API Gateway y Lambda conectan los controles con almacenamiento y Bedrock.",
}


async def main():
    output = Path(__file__).resolve().parent / "diagnostics" / "voz"
    output.mkdir(parents=True, exist_ok=True)
    for key, text in LINES.items():
        await edge_tts.Communicate(text, "es-AR-ElenaNeural", rate="+5%").save(str(output / f"{key}.mp3"))
        print(f"Narración lista: {key}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
