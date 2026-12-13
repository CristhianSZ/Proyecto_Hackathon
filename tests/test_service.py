import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from silencio.service import DemoService


class DemoServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.service = DemoService(Path(self.temp.name) / "runs.sqlite")

    def test_demo_keeps_last_approved_result(self):
        clean = self.service.run("clean", 0)
        failed = self.service.run("price_scale", 50)
        self.assertEqual(clean["status"], "approved")
        self.assertEqual(failed["status"], "retained")
        self.assertEqual(self.service.published()["run_id"], clean["run_id"])
        self.assertGreater(len(failed["findings"]), 0)
        self.assertEqual(failed["contract_version"], "1")
        self.assertTrue(failed["created_at"])
        self.assertIn("dashboard de precios", failed["affected_products"])
        corrected = self.service.run("clean", 0)
        self.assertEqual(corrected["status"], "approved")
        self.assertEqual(self.service.published()["run_id"], corrected["run_id"])
        self.assertEqual(self.service.get(failed["run_id"])["status"], "retained")

    def test_legitimate_change_preserves_historical_reference(self):
        result = self.service.run("legitimate_change", 100)
        self.assertEqual(result["status"], "approved")
        self.assertAlmostEqual(result["comparison"]["median_percent"], 50)
        self.assertEqual(self.service.overview()["baseline"], result["baseline"])

    def test_retry_keeps_same_run_and_rejects_changed_request(self):
        first = self.service.run("missing", 50, "test-retry")
        self.assertEqual(self.service.run("missing", 50, "test-retry"), first)
        with self.assertRaises(ValueError):
            self.service.run("clean", 0, "test-retry")

    def test_investigation_failure_preserves_incident(self):
        run = self.service.run("missing", 50)
        with patch.dict("os.environ", {"SILENCIO_ENABLE_BEDROCK": "1", "SILENCIO_LLM": "bedrock"}), patch("silencio.service.investigate", side_effect=RuntimeError("Bedrock no disponible")):
            result = self.service.investigate(run["run_id"])
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(self.service.get(run["run_id"])["status"], "retained")

    def test_investigation_is_saved_with_run(self):
        run = self.service.run("missing", 50)
        report = {"status": "completed", "text": "Evidencia disponible", "steps": [{"tool": "obtener_evidencia"}]}
        with patch.dict("os.environ", {"SILENCIO_ENABLE_BEDROCK": "1", "SILENCIO_LLM": "bedrock"}), patch("silencio.service.investigate", return_value=report):
            self.service.investigate(run["run_id"])
        self.assertEqual(self.service.get(run["run_id"])["investigations"][0], report)

    def test_resolution_records_a_note_without_publishing_bad_data(self):
        clean = self.service.run("clean", 0)
        incident = self.service.run("missing", 50)
        self.service.resolve(incident["run_id"], "Se revisó la paginación")
        self.assertEqual(self.service.get(incident["run_id"])["resolution"], "Se revisó la paginación")
        self.assertEqual(self.service.published()["run_id"], clean["run_id"])
