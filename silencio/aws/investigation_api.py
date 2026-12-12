"""Adaptador HTTP API v2; las dependencias se inyectan para probarlo localmente.

Debe invocarse únicamente a través de un autorizador JWT de API Gateway y con
una política que impida invocaciones directas de clientes no autorizados.
"""

import json
import uuid


def _reply(status, payload):
    return {"statusCode": status, "headers": {"Content-Type": "application/json; charset=utf-8",
                                               "Cache-Control": "no-store"},
            "body": json.dumps(payload, ensure_ascii=False)}


def make_handler(store, get_run, dispatch, clock):
    """Crear handler; get_run(owner, run_id) debe aplicar autorización por dueño."""
    def handler(event, context=None):
        claims = (event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims") or {})
        owner = claims.get("sub")
        if not isinstance(owner, str) or not owner:
            return _reply(401, {"error": "Autenticación requerida"})
        method = event.get("requestContext", {}).get("http", {}).get("method")
        route = event.get("routeKey")
        try:
            if route == "POST /investigations" and method == "POST":
                raw = event.get("body") or "{}"
                if event.get("isBase64Encoded") or not isinstance(raw, str) or len(raw.encode("utf-8")) > 10000:
                    return _reply(400, {"error": "Solicitud inválida"})
                body = json.loads(raw)
                if not isinstance(body, dict) or set(body) != {"run_id", "investigation_id"}:
                    return _reply(400, {"error": "Se requieren run_id e investigation_id"})
                run_id = body["run_id"]
                if not isinstance(run_id, str) or not run_id or len(run_id) > 128:
                    return _reply(400, {"error": "Ejecución inválida"})
                investigation_id = str(uuid.UUID(body["investigation_id"]))
                run = get_run(owner, run_id)
                if not run:
                    return _reply(404, {"error": "Ejecución no encontrada"})
                if not run.get("findings"):
                    return _reply(409, {"error": "La ejecución no tiene hallazgos"})
                item = store.create(owner, investigation_id, run_id, clock())
                if item["status"] == "pending":
                    # Repetir el despacho tras un fallo es seguro solamente si el worker
                    # adquiere una concesión condicional antes de llamar al modelo.
                    dispatch(owner, investigation_id)
                return _reply(202, {"investigation_id": investigation_id, "status": item["status"]})
            if route == "POST /investigations/{investigation_id}/retry" and method == "POST":
                investigation_id = str(uuid.UUID((event.get("pathParameters") or {}).get("investigation_id")))
                item = store.get(owner, investigation_id)
                if not item or not get_run(owner, item["run_id"]):
                    return _reply(404, {"error": "Investigación no encontrada"})
                if item["status"] == "processing" and item.get("lease_until", float("inf")) < int(clock()):
                    try:
                        if item.get("recovery_count", 0) >= 1:
                            store.fail_expired(owner, investigation_id, clock())
                            return _reply(200, {"investigation_id": investigation_id, "status": "failed"})
                        store.recover_expired(owner, investigation_id, clock())
                    except Exception as exc:
                        if getattr(exc, "response", {}).get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                            return _reply(409, {"error": "La investigación cambió o ya se recuperó"})
                        raise
                elif item["status"] != "pending":
                    return _reply(409, {"error": "La investigación no está pendiente ni tiene una concesión vencida"})
                dispatch(owner, investigation_id)
                return _reply(202, {"investigation_id": investigation_id, "status": "pending"})
            if route == "GET /investigations/{investigation_id}" and method == "GET":
                investigation_id = str(uuid.UUID((event.get("pathParameters") or {}).get("investigation_id")))
                item = store.get(owner, investigation_id)
                if not item:
                    return _reply(404, {"error": "Investigación no encontrada"})
                # No exponer claves internas, tokens de concesión ni rutas de S3.
                retry_available = (item["status"] == "pending" or
                                   (item["status"] == "processing" and item.get("lease_until", float("inf")) < int(clock())))
                recovery_action = ("mark_failed" if retry_available and item["status"] == "processing"
                                   and item.get("recovery_count", 0) >= 1 else "retry" if retry_available else None)
                return _reply(200, {"investigation_id": investigation_id, "run_id": item["run_id"],
                                    "status": item["status"], "retry_available": retry_available,
                                    "recovery_action": recovery_action})
            return _reply(404, {"error": "Ruta no encontrada"})
        except (TypeError, ValueError, json.JSONDecodeError):
            return _reply(400, {"error": "Solicitud inválida o identificador en conflicto"})
        except Exception:
            return _reply(503, {"error": "Servicio no disponible; puede reintentar con el mismo identificador"})
    return handler
