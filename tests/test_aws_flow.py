"""Recorrido completo con dependencias simuladas: API -> despacho -> worker -> informe."""
import json
import unittest

from silencio.aws.investigation_api import make_handler
from silencio.aws.investigation_store import InvestigationStore
from silencio.aws.investigation_worker import make_worker
from test_aws_investigation_api import event
from test_aws_investigation_store import FakeTable, ID

GET = "GET /investigations/{investigation_id}"


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.store = InvestigationStore(FakeTable())
        self.reports, self.queue = {}, []
        run = lambda owner, rid: {"findings": [1]} if owner == "ana" and rid == "r" else None
        self.api = make_handler(self.store, run, lambda o, i: self.queue.append({"owner": o, "investigation_id": i}), lambda: 100)
        self.worker = make_worker(self.store, run, lambda r: {"status": "completed"},
                                  lambda o, i, t, rep: self.reports.setdefault(t, rep) and t + ".json", lambda: 100)
        self.post = event("POST", "POST /investigations", body={"run_id": "r", "investigation_id": ID})

    def status(self, owner="ana"):
        r = self.api(event("GET", GET, owner))
        return r["statusCode"], json.loads(r["body"]).get("status")

    def test_happy_path_and_duplicate_delivery(self):
        self.assertEqual(self.api(self.post)["statusCode"], 202)
        self.assertEqual(self.status(), (200, "pending"))
        self.worker(self.queue[0])
        self.worker(self.queue[0])  # entrega duplicada: no repite el modelo
        self.assertEqual(self.status(), (200, "completed"))
        self.assertEqual(len(self.reports), 1)

    def test_repeated_post_is_idempotent_and_other_user_sees_nothing(self):
        self.api(self.post)
        self.api(self.post)
        self.assertEqual(self.status("otra"), (404, None))


if __name__ == "__main__":
    unittest.main()
