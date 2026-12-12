import unittest

from silencio.aws.investigation_store import InvestigationStore
from silencio.aws.investigation_worker import make_worker
from test_aws_investigation_store import FakeTable, ConditionalFailure, ID


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.store = InvestigationStore(FakeTable())
        self.store.create("ana", ID, "r", 0)
        self.reports = []
        self.calls = []

    def worker(self, clock=lambda: 10):
        return make_worker(self.store, lambda owner, rid: {"run_id": rid},
                           lambda run: self.calls.append(run) or {"status": "completed", "text": "ok"},
                           lambda owner, iid, token, report: self.reports.append((token, report)) or f"{token}.json",
                           clock)

    def test_completion_and_duplicate_does_not_call_model(self):
        worker = self.worker()
        event = {"owner": "ana", "investigation_id": ID}
        self.assertEqual(worker(event)["status"], "completed")
        self.assertEqual(worker(event)["status"], "completed")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(self.reports), 1)

    def test_concurrent_attempt_does_not_call_model(self):
        self.store.claim("ana", ID, "already-working", 1, 100)
        with self.assertRaises(ConditionalFailure):
            self.worker()({"owner": "ana", "investigation_id": ID})
        self.assertEqual(self.calls, [])

    def test_expired_worker_does_not_publish_result(self):
        times = iter([1, 500])
        with self.assertRaises(ConditionalFailure):
            self.worker(lambda: next(times))({"owner": "ana", "investigation_id": ID})
        self.assertEqual(self.store.get("ana", ID)["status"], "processing")
