"""Procesamiento de investigación con concesión y dependencias inyectadas."""

import uuid


def make_worker(store, get_run, investigate, save_report, clock, lease_seconds=180):
    def worker(event, context=None):
        owner, investigation_id = event["owner"], event["investigation_id"]
        item = store.get(owner, investigation_id)
        if not item:
            raise ValueError("Investigación no encontrada")
        if item["status"] in {"completed", "partial", "failed"}:
            return {"status": item["status"]}
        token = str(uuid.uuid4())
        # Si otro intento tiene la concesión, propagar el fallo: el evento no
        # debe darse por procesado mientras el primer intento pueda fallar.
        item = store.claim(owner, investigation_id, token, clock(), lease_seconds)
        run = get_run(owner, item["run_id"])
        if not run:
            raise RuntimeError("No se puede recuperar el incidente autorizado")
        report = investigate(run)
        if report.get("status") not in {"completed", "partial"}:
            raise RuntimeError("La investigación no produjo un informe válido")
        # La ruta debe ser inmutable por intento para que un trabajador vencido
        # no sobrescriba los bytes de un resultado publicado por otro intento.
        result_key = save_report(owner, investigation_id, token, report)
        store.finish(owner, investigation_id, token, clock(), report["status"], result_key)
        return {"status": report["status"]}
    return worker
