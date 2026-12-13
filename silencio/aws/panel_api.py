"""Rutas /api/* del panel en la nube, con las mismas formas que el servidor local.

Cada ejecución es runs/<sub>/<run_id>.json. La investigación de una ejecución usa un
identificador derivado (uuid5) del run_id, así crearla dos veces es idempotente.
"""
import csv
import json
import uuid
from datetime import datetime, timezone

from silencio import bench
from silencio.aws.investigation_api import _reply
from silencio.engine import evaluate, metrics, simulate
from silencio.service import DATA, POLICY

_NS = uuid.UUID("6f1c1d6e-0000-4000-8000-000000000001")
with DATA.open(encoding="utf-8-sig", newline="") as _f:
    SOURCE = list(csv.DictReader(_f))
for _i, _row in enumerate(SOURCE, start=1):
    _row["id"] = str(_i)


def inv_id(run_id):
    return str(uuid.uuid5(_NS, run_id))


def make_panel(store, io, dispatch, load_report, clock, run_limit=50, job_limit=20, bench_limit=20,
               global_run_limit=1000, global_job_limit=200, global_bench_limit=300):
    """io: get(key)->dict|None, put(key, dict), recent(prefix, n)->[keys]."""
    def quota(owner, name, per_user, overall):
        """Tope diario por usuario y tope global: el registro abierto no multiplica el gasto."""
        return store.take_quota(owner, name, clock(), per_user) and store.take_quota("GLOBAL", name, clock(), overall)

    def run_key(owner, run_id):
        return f"runs/{owner}/{str(uuid.UUID(run_id))}.json"

    def job_view(owner, item):
        status = item["status"]
        if status == "processing" and item.get("lease_until", 0) < int(clock()):
            status = "failed"
        report = None
        if status in {"completed", "partial"} and item.get("result_key"):
            report = load_report(owner, inv_id(item["run_id"]), item["result_key"])
        return {"id": inv_id(item["run_id"]), "run_id": item["run_id"], "status": status,
                "attempts": 1 + item.get("recovery_count", 0), "report": report,
                "manual_retries": item.get("recovery_count", 0)}

    def with_reports(owner, run):
        item = store.get(owner, inv_id(run["run_id"]))
        job = job_view(owner, item) if item else None
        return {**run, "investigations": [job["report"]] if job and job["report"] else []}

    def handler(event, context=None):
        claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims") or {}
        owner = claims.get("sub")
        if not isinstance(owner, str) or not owner:
            return _reply(401, {"error": "Autenticación requerida"})
        method, path = event["requestContext"]["http"]["method"], event.get("rawPath", "")
        try:
            body = {}
            if method == "POST":
                raw = event.get("body") or "{}"
                limit = bench.MAX_CATALOG_BYTES if path == "/api/bench" else 10000
                if event.get("isBase64Encoded") or len(raw) > limit:
                    raise ValueError("Solicitud inválida")
                body = json.loads(raw)
                if not isinstance(body, dict):
                    raise ValueError("Se requiere un objeto JSON")
            parts = path.strip("/").split("/")  # ["api", ...]
            if method == "GET" and parts[1:] == ["overview"]:
                runs = [io.get(k) for k in io.recent(f"runs/{owner}/", 10)]
                runs = [r for r in runs if r]
                pointer = store.published(owner)
                published = io.get(run_key(owner, pointer["run_id"])) if pointer else None
                if published and published.get("status") != "approved":
                    raise ValueError("La referencia publicada es inválida")
                return _reply(200, {"baseline": metrics(SOURCE, POLICY), "published": published, "publication_scope": "owner_pointer",
                                    "runs": [{"run_id": r["run_id"], "status": r["status"], "created": r.get("created_at")} for r in runs]})
            if method == "GET" and parts[1:] == ["bench", "catalog"]:
                return _reply(200, bench.export_catalog())
            if method == "POST" and parts[1:] == ["bench"]:
                if not quota(owner, "bench", bench_limit, global_bench_limit):
                    return _reply(429, {"error": "Alcanzaste el límite diario del banco de pruebas"})
                cases, sample = (bench.import_catalog(body["catalog"]) if "catalog" in body else
                                 (bench.validate_catalog(json.loads(bench.CATALOG.read_text(encoding="utf-8"))), None))
                key = f"bench/{owner}/last.json"
                previous = io.get(key)
                outcome = bench.run_cases(cases, body.get("policy"), previous["results"] if previous else None)
                outcome["sample_matches"] = None if sample is None else sample == bench.sample_hash()
                io.put(key, {"results": outcome["results"]})
                return _reply(200, outcome)
            if method == "POST" and parts[1:] == ["runs"]:
                scenario, percent = body.get("scenario", "clean"), int(body.get("percent", 0))
                if not quota(owner, "runs", run_limit, global_run_limit):
                    return _reply(429, {"error": "Alcanzaste el límite diario de experimentos"})
                source, candidate, reference = simulate(SOURCE, scenario, percent)
                result = evaluate(source, candidate, POLICY, reference=reference)
                run_id = str(uuid.uuid4())
                result.update({"run_id": run_id, "dataset_id": "autos-demo", "scenario": scenario, "percent": percent,
                               "source_count": len(SOURCE), "contract_version": "1", "affected_products": ["dashboard de precios"],
                               "created_at": datetime.now(timezone.utc).isoformat()})
                io.put(run_key(owner, run_id), result)
                if result["status"] == "approved":
                    store.publish(owner, run_id, result["created_at"])
                return _reply(201, {**result, "investigations": []})
            if method == "GET" and len(parts) == 3 and parts[1] == "runs":
                run = io.get(run_key(owner, parts[2]))
                if not run:
                    return _reply(404, {"error": "Ejecución no encontrada"})
                return _reply(200, with_reports(owner, {**run, "resolution": run.get("resolution")}))
            if method == "GET" and len(parts) == 4 and parts[1] == "runs" and parts[3] == "job":
                item = store.get(owner, inv_id(str(uuid.UUID(parts[2]))))
                return _reply(200, job_view(owner, item) if item else None)
            if method == "POST" and parts[1:] == ["jobs"]:
                run_id = str(uuid.UUID(body.get("run_id", "")))
                run = io.get(run_key(owner, run_id))
                if not run:
                    return _reply(404, {"error": "Ejecución no encontrada"})
                if not run.get("findings"):
                    raise ValueError("La ejecución no tiene hallazgos")
                if not store.get(owner, inv_id(run_id)) and not quota(owner, "jobs", job_limit, global_job_limit):
                    return _reply(429, {"error": "Alcanzaste el límite diario de investigaciones"})
                item = store.create(owner, inv_id(run_id), run_id, clock())
                if item["status"] == "pending":
                    dispatch(owner, inv_id(run_id))
                return _reply(202, job_view(owner, item))
            if method == "GET" and len(parts) == 3 and parts[1] == "jobs":
                item = store.get(owner, str(uuid.UUID(parts[2])))
                if not item:
                    return _reply(404, {"error": "Investigación no encontrada"})
                return _reply(200, job_view(owner, item))
            if method == "POST" and len(parts) == 4 and parts[1] == "jobs" and parts[3] == "retry":
                iid = str(uuid.UUID(parts[2]))
                item = store.get(owner, iid)
                if not item:
                    return _reply(404, {"error": "Investigación no encontrada"})
                if job_view(owner, item)["status"] != "failed" or item.get("recovery_count", 0) >= 1:
                    return _reply(409, {"error": "La investigación no admite reintento"})
                item = store.recover_expired(owner, iid, clock())
                dispatch(owner, iid)
                return _reply(202, job_view(owner, item))
            if method == "POST" and len(parts) == 3 and parts[1] == "resolve":
                key = run_key(owner, parts[2])
                run = io.get(key)
                note = body.get("note")
                if not run or run["status"] != "retained":
                    raise ValueError("No se encontró un incidente retenido")
                if not isinstance(note, str) or not note.strip() or len(note) > 2000:
                    raise ValueError("La resolución debe tener entre 1 y 2000 caracteres")
                run["resolution"] = note.strip()
                io.put(key, run)
                return _reply(200, with_reports(owner, run))
            return _reply(404, {"error": "No encontrado"})
        except (TypeError, ValueError, KeyError, json.JSONDecodeError) as exc:
            return _reply(400, {"error": str(exc) if isinstance(exc, ValueError) else "Solicitud inválida"})
        except Exception:
            return _reply(503, {"error": "Servicio no disponible; puede reintentar"})
    return handler
