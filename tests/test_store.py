import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from silencio.store import Store


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / "runs.sqlite")

    def test_retention_and_idempotence(self):
        first = self.store.record("1", {"status": "approved", "metrics": {"median": 10}})
        self.assertEqual(first, self.store.record("1", {"status": "approved", "metrics": {"median": 10}}))
        self.store.record("2", {"status": "retained", "metrics": {"median": 1}})
        self.assertEqual(self.store.latest_published()["metrics"]["median"], 10)
        self.assertEqual(self.store.get("2")["status"], "retained")
        with self.assertRaises(ValueError):
            self.store.record("1", {"status": "retained"})

    def test_parallel_runs_remain_separate(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda n: self.store.record(str(n), {"status": "retained", "value": n}), [1, 2]))
        self.assertEqual(self.store.get("1")["value"], 1)
        self.assertEqual(self.store.get("2")["value"], 2)
