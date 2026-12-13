"""Integra capturas auténticas de AWS y el ensayo local grabado."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
base = json.loads((root / "storyboard.json").read_text(encoding="utf-8"))
by_id = {scene["id"]: scene for scene in base["scenes"]}


def still(name, filename, seconds, caption):
    return {"id": name, "purpose": "Evidencia real de la aplicación o infraestructura",
            "kind": "still", "source": "diagnostics/" + filename, "duration": seconds,
            "caption": {"text": caption, "placement": "bottom"}, "camera": None, "transition": "cut"}


cloud = [
    still("cloud-login", "cloud-login.png", 4.2, "Acceso: formulario real sin credenciales"),
    still("cloud-panel", "cloud-authenticated.png", 6.5, "Panel en AWS: incidente retenido"),
    still("cloud-report", "cloud-report.png", 5.2, "Investigación real desde el panel en AWS"),
    still("cloud-backend", "cloudformation-focused-crop.png", 4.0, "CloudFormation: recursos del backend"),
    still("cloud-storage", "cloudformation-storage-crop.png", 4.3, "CloudFormation: S3 y DynamoDB"),
    still("cloud-identity", "cloudformation-more-crop.png", 4.0, "CloudFormation: Amazon Cognito"),
    still("cloud-architecture", "arquitectura-aws.png", 10.0, "Arquitectura comprobada en Ohio"),
]
local = [by_id[name].copy() for name in ("limpio", "perdida", "evidencia", "cierre")]
for scene in local:
    scene["caption"] = {**scene["caption"], "text": "Ensayo local: " + scene["caption"]["text"]}
base["scenes"] = [by_id["opening-hold"], by_id["inicio"], *cloud, *local]
base["video"]["audio"] = True
output = root / "storyboard-aws.json"
output.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Storyboard: {output}")
