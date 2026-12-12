"""Investigación acotada mediante Bedrock y herramientas de lectura."""

import os


def investigate(run):
    try:
        import boto3
    except ImportError as exc:
        raise RuntimeError("Instalá boto3 para investigar con Bedrock") from exc

    client = boto3.client("bedrock-runtime", region_name=os.getenv("AWS_REGION", "us-east-2"))
    model = os.getenv("BEDROCK_MODEL_ID", "us.amazon.nova-micro-v1:0")
    tools = {"toolSpec": {"name": "obtener_evidencia", "description": "Consulta los controles y métricas de la ejecución actual.",
                           "inputSchema": {"json": {"type": "object", "properties": {}, "additionalProperties": False}}}}
    messages = [{"role": "user", "content": [{"text": f"Investigá la ejecución {run['run_id']}. Consultá la herramienta. Separá hechos, hipótesis e información faltante."}]}]
    steps = []
    usage = {"inputTokens": 0, "outputTokens": 0}
    for _ in range(3):
        response = client.converse(modelId=model, messages=messages, toolConfig={"tools": [tools]},
                                   inferenceConfig={"maxTokens": 600})
        for key in usage:
            usage[key] += response.get("usage", {}).get(key, 0)
        message = response["output"]["message"]
        messages.append(message)
        requests = [block["toolUse"] for block in message["content"] if "toolUse" in block]
        if not requests:
            text = "\n".join(block["text"] for block in message["content"] if "text" in block)
            if not steps:
                raise RuntimeError("El modelo no consultó evidencia")
            return {"status": "completed", "text": text, "steps": steps, "usage": usage, "model": model}
        results = []
        for request in requests:
            if request["name"] != "obtener_evidencia":
                raise RuntimeError("Herramienta desconocida")
            evidence = {key: run[key] for key in ("run_id", "findings", "metrics", "baseline", "status")}
            steps.append({"tool": request["name"], "arguments": request.get("input", {}),
                          "run_id": run["run_id"], "result": evidence})
            results.append({"toolResult": {"toolUseId": request["toolUseId"], "content": [{"json": evidence}]}})
        messages.append({"role": "user", "content": results})
    raise RuntimeError("Se alcanzó el límite de pasos de investigación")
