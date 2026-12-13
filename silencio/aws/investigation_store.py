"""Operaciones condicionales para el estado de investigaciones en DynamoDB.

Recibe una tabla boto3 ya configurada. La identidad debe venir del autorizador,
no de la solicitud del navegador. No implementa la invocación de Lambda.
"""

import hashlib
import uuid
from datetime import datetime, timezone


def _key(owner, investigation_id):
    if not isinstance(owner, str) or not owner or len(owner) > 256:
        raise ValueError("Identidad inválida")
    try:
        canonical = str(uuid.UUID(investigation_id))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Investigación inválida") from exc
    return {"pk": "USER#" + hashlib.sha256(owner.encode("utf-8")).hexdigest(),
            "sk": "INV#" + canonical}


class InvestigationStore:
    def __init__(self, table):
        self.table = table

    def get(self, owner, investigation_id):
        return self.table.get_item(Key=_key(owner, investigation_id), ConsistentRead=True).get("Item")

    def published(self, owner):
        key = {"pk": _key(owner, str(uuid.UUID(int=0)))["pk"], "sk": "PUBLISHED#autos-demo"}
        return self.table.get_item(Key=key, ConsistentRead=True).get("Item")

    def publish(self, owner, run_id, created_at):
        """Actualiza solo si la ejecución aprobada es más reciente; el objeto debe existir."""
        run_id = str(uuid.UUID(run_id))
        key = {"pk": _key(owner, run_id)["pk"], "sk": "PUBLISHED#autos-demo"}
        try:
            self.table.put_item(Item={**key, "run_id": run_id, "created_at": created_at},
                                ConditionExpression="attribute_not_exists(pk) OR created_at < :created",
                                ExpressionAttributeValues={":created": created_at})
            return True
        except Exception as exc:
            if getattr(exc, "response", {}).get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return False
            raise

    def create(self, owner, investigation_id, run_id, now):
        if not isinstance(run_id, str) or not run_id or len(run_id) > 128:
            raise ValueError("Ejecución inválida")
        item = {**_key(owner, investigation_id), "run_id": run_id, "status": "pending", "created_at": int(now)}
        try:
            self.table.put_item(Item=item, ConditionExpression="attribute_not_exists(pk) AND attribute_not_exists(sk)")
            return item
        except Exception as exc:
            if getattr(exc, "response", {}).get("Error", {}).get("Code") != "ConditionalCheckFailedException":
                raise
            existing = self.get(owner, investigation_id)
            if not existing or existing.get("run_id") != run_id:
                raise ValueError("El identificador ya pertenece a otra ejecución") from exc
            return existing

    def take_quota(self, owner, name, now, limit):
        """Cuenta atómica por usuario y día UTC; devuelve False si ya se alcanzó el límite."""
        day = datetime.fromtimestamp(int(now), timezone.utc).strftime("%Y-%m-%d")
        key = {"pk": "USER#" + hashlib.sha256(owner.encode("utf-8")).hexdigest(), "sk": f"QUOTA#{name}#{day}"}
        try:
            self.table.update_item(
                Key=key, UpdateExpression="ADD used :one SET expires_at = :exp",
                ConditionExpression="attribute_not_exists(used) OR used < :limit",
                ExpressionAttributeValues={":one": 1, ":limit": limit, ":exp": int(now) + 172800},
                ReturnValues="NONE")
            return True
        except Exception as exc:
            if getattr(exc, "response", {}).get("Error", {}).get("Code") != "ConditionalCheckFailedException":
                raise
            return False

    def claim(self, owner, investigation_id, token, now, lease_seconds):
        if not isinstance(token, str) or not token or len(token) > 128 or not 1 <= lease_seconds <= 3600:
            raise ValueError("Concesión inválida")
        now = int(now)
        result = self.table.update_item(
            Key=_key(owner, investigation_id),
            UpdateExpression="SET #status = :processing, lease_token = :token, lease_until = :until",
            ConditionExpression="attribute_exists(pk) AND #status = :pending",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":processing": "processing", ":pending": "pending", ":token": token,
                                       ":until": now + int(lease_seconds)},
            ReturnValues="ALL_NEW")
        return result["Attributes"]

    def recover_expired(self, owner, investigation_id, now):
        """Permite una recuperación explícita y atómica de una concesión vencida."""
        result = self.table.update_item(
            Key=_key(owner, investigation_id),
            UpdateExpression="SET #status = :pending, recovery_count = if_not_exists(recovery_count, :zero) + :one REMOVE lease_token, lease_until",
            ConditionExpression="#status = :processing AND lease_until < :now AND (attribute_not_exists(recovery_count) OR recovery_count < :one)",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":pending": "pending", ":processing": "processing", ":now": int(now),
                                       ":zero": 0, ":one": 1}, ReturnValues="ALL_NEW")
        return result["Attributes"]

    def fail_expired(self, owner, investigation_id, now):
        """Cierra un intento recuperado que también venció, sin tocar lotes."""
        result = self.table.update_item(
            Key=_key(owner, investigation_id),
            UpdateExpression="SET #status = :failed REMOVE lease_token, lease_until",
            ConditionExpression="#status = :processing AND lease_until < :now AND recovery_count >= :one",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":failed": "failed", ":processing": "processing", ":now": int(now), ":one": 1},
            ReturnValues="ALL_NEW")
        return result["Attributes"]

    def finish(self, owner, investigation_id, token, now, status, result_key):
        if status not in {"completed", "partial", "failed"} or not isinstance(result_key, str) or not result_key:
            raise ValueError("Resultado inválido")
        result = self.table.update_item(
            Key=_key(owner, investigation_id),
            UpdateExpression="SET #status = :status, result_key = :result REMOVE lease_token, lease_until",
            ConditionExpression="#status = :processing AND lease_token = :token AND lease_until >= :now",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":status": status, ":result": result_key, ":processing": "processing",
                                       ":token": token, ":now": int(now)},
            ReturnValues="ALL_NEW")
        return result["Attributes"]
