"""Caso de demostración con referencia reproducible de autos."""

import csv
import os
import uuid
from pathlib import Path

from silencio.engine import evaluate, metrics, simulate
from silencio.investigator import investigate, investigate_ollama
from silencio.store import Store

DATA = Path(__file__).resolve().parent.parent / "data" / "autos.csv"
POLICY = {"id_field": "id", "value_field": "price", "group_field": "fuel",
          "required_fields": ["id"], "min_coverage": 0.9,
          "max_null_fraction": 0.05, "max_median_change": 0.3}


class DemoService:
    def __init__(self, database):
        self.store = Store(database)
        with DATA.open(encoding="utf-8-sig", newline="") as stream:
            self.source = list(csv.DictReader(stream))
        # El CSV histórico no incluye identificadores. Son estables dentro de esta muestra.
        for index, row in enumerate(self.source, start=1):
            row["id"] = str(index)

    def run(self, scenario, percent, run_id=None):
        source, candidate, reference = simulate(self.source, scenario, percent)
        result = evaluate(source, candidate, POLICY, reference=reference)
        run_id = run_id or str(uuid.uuid4())
        result.update({"run_id": run_id, "dataset_id": "autos-demo", "scenario": scenario,
                       "percent": percent, "source_count": len(self.source), "contract_version": "1",
                       "affected_products": ["dashboard de precios"]})
        return self.store.record(run_id, result)

    def get(self, run_id):
        return self.store.get(run_id)

    def published(self):
        return self.store.latest_published()

    def resolve(self, run_id, note):
        run = self.get(run_id)
        if not run or run["status"] != "retained":
            raise ValueError("No se encontró un incidente retenido")
        if not isinstance(note, str) or not note.strip() or len(note) > 2000:
            raise ValueError("La resolución debe tener entre 1 y 2000 caracteres")
        self.store.resolve(run_id, note.strip())
        return self.get(run_id)

    def overview(self):
        return {"baseline": metrics(self.source, POLICY), "published": self.published(),
                "runs": self.store.list_runs()}

    def investigate(self, run_id):
        report = self.generate_investigation(run_id)
        self.store.record_investigation(run_id, report)
        return report

    def generate_investigation(self, run_id):
        run = self.get(run_id)
        if not run:
            raise ValueError("Ejecución no encontrada")
        provider = os.getenv("SILENCIO_LLM", "ollama").lower()
        if provider == "bedrock" and os.getenv("SILENCIO_ENABLE_BEDROCK") != "1":
            return {"status": "unavailable", "text": "Bedrock está desactivado en el entorno local. La evidencia sigue accesible."}
        try:
            if provider == "ollama":
                report = investigate_ollama(run)
            elif provider == "bedrock":
                report = investigate(run)
            else:
                raise ValueError("Proveedor no reconocido")
        except Exception:
            report = {"status": "unavailable", "text": "Investigación no disponible. Revisá que Ollama esté iniciado y el modelo instalado, o la configuración del proveedor. La evidencia sigue accesible."}
        return report
