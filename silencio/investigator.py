"""Investigación acotada con herramientas de lectura."""

import json
import os
from urllib.request import Request, urlopen


def investigate_ollama(run):
    """Consulta únicamente el servidor Ollama local y exige lectura de evidencia."""
    model = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")
    tool = {"type": "function", "function": {"name": "obtener_evidencia",
            "description": "Consulta los controles y métricas de la ejecución actual.",
            "parameters": {"type": "object", "properties": {}, "required": []}}}
    messages = [{"role": "user", "content": "Consultá la herramienta obtener_evidencia y luego explicá brevemente en español los hechos, hipótesis e información faltante. No inventes datos."}]
    steps = []
    usage = {"inputTokens": 0, "outputTokens": 0}
    for _ in range(3):
        body = json.dumps({"model": model, "messages": messages, "tools": [tool],
                           "stream": False, "think": False,
                           "options": {"num_predict": 400, "num_ctx": 4096}}).encode("utf-8")
        request = Request("http://127.0.0.1:11434/api/chat", data=body,
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=120) as response:
            result = json.load(response)
        usage["inputTokens"] += result.get("prompt_eval_count", 0)
        usage["outputTokens"] += result.get("eval_count", 0)
        message = result["message"]
        messages.append(message)
        calls = message.get("tool_calls", [])
        if not calls:
            if not steps or not message.get("content", "").strip():
                raise RuntimeError("El modelo no produjo una respuesta basada en evidencia")
            return {"status": "completed", "text": message["content"], "steps": steps,
                    "usage": usage, "model": model, "provider": "ollama"}
        for call in calls:
            function = call.get("function", {})
            if function.get("name") != "obtener_evidencia" or function.get("arguments", {}) != {}:
                raise RuntimeError("Solicitud de herramienta inválida")
            evidence = {key: run[key] for key in ("run_id", "findings", "metrics", "baseline", "status")}
            steps.append({"tool": "obtener_evidencia", "arguments": {}, "run_id": run["run_id"], "result": evidence})
            messages.append({"role": "tool", "tool_name": "obtener_evidencia",
                             "content": json.dumps(evidence, ensure_ascii=False)})
    raise RuntimeError("Se alcanzó el límite de pasos de investigación")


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
