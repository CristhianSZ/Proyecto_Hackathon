"""Adaptadores AWS inyectables; no crean clientes ni recursos por sí mismos."""

import hashlib
import json
import uuid

MAX_REPORT_BYTES = 1024 * 1024


def _prefix(owner, investigation_id):
    if not isinstance(owner, str) or not owner or len(owner) > 256:
        raise ValueError("Identidad inválida")
    canonical = str(uuid.UUID(investigation_id))
    return f"investigations/{hashlib.sha256(owner.encode('utf-8')).hexdigest()}/{canonical}/"


def make_dispatch(client, function_name):
    if not function_name:
        raise ValueError("Falta la función investigadora")
    def dispatch(owner, investigation_id):
        _prefix(owner, investigation_id)
        payload = json.dumps({"owner": owner, "investigation_id": str(uuid.UUID(investigation_id))}).encode("utf-8")
        response = client.invoke(FunctionName=function_name, InvocationType="Event", Payload=payload)
        if response.get("StatusCode") != 202:
            raise RuntimeError("Lambda no aceptó la investigación")
    return dispatch


def make_reports(client, bucket):
    if not bucket:
        raise ValueError("Falta el bucket de informes")
    def save(owner, investigation_id, token, report):
        token = str(uuid.UUID(token))
        key = _prefix(owner, investigation_id) + token + ".json"
        body = json.dumps(report, ensure_ascii=False, allow_nan=False).encode("utf-8")
        if len(body) > MAX_REPORT_BYTES:
            raise ValueError("Informe demasiado grande")
        client.put_object(Bucket=bucket, Key=key, Body=body, ContentType="application/json", IfNoneMatch="*")
        return key

    def load(owner, investigation_id, key):
        prefix = _prefix(owner, investigation_id)
        if not isinstance(key, str) or not key.startswith(prefix):
            raise ValueError("Ruta de informe no autorizada")
        name = key[len(prefix):]
        if not name.endswith(".json") or str(uuid.UUID(name[:-5])) + ".json" != name:
            raise ValueError("Ruta de informe inválida")
        response = client.get_object(Bucket=bucket, Key=key)
        stream = response["Body"]
        try:
            if response.get("ContentLength", 0) > MAX_REPORT_BYTES:
                raise ValueError("Informe demasiado grande")
            body = stream.read(MAX_REPORT_BYTES + 1)
            if len(body) > MAX_REPORT_BYTES:
                raise ValueError("Informe demasiado grande")
            result = json.loads(body)
            if not isinstance(result, dict):
                raise ValueError("Informe inválido")
            return result
        finally:
            stream.close()
    return save, load
