import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from silencio.local_jobs import LimitError, LocalJobs
from silencio.service import DemoService


def wait_for(predicate, timeout=4):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.01)
    raise AssertionError("El estado esperado no apareció")


class LocalJobsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.service = DemoService(Path(self.temp.name) / "runs.sqlite")
        self.run = self.service.run("missing", 50)["run_id"]
        self.jobs = None

    def tearDown(self):
        if self.jobs:
            self.jobs.close()
        self.temp.cleanup()

    def test_concurrent_requests_share_job_and_runs_are_isolated(self):
        gate = threading.Event()
        other = self.service.run("price_scale", 50)["run_id"]
        def investigate(run):
            gate.wait(2)
            return {"status": "completed", "text": run}
        self.jobs = LocalJobs(self.service.store, investigate, interval=.01)
        # Mantener los workers ocupados para que todas las solicitudes vean el trabajo activo.
        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(lambda _: self.jobs.start(self.run)["id"], range(8)))
        self.assertEqual(len(set(ids)), 1)
        other_id = self.jobs.start(other)["id"]
        self.assertNotEqual(ids[0], other_id)
        self.assertEqual(self.jobs.get(ids[0])["run_id"], self.run)
        gate.set()
        wait_for(lambda: self.jobs.get(ids[0])["status"] == "completed")
        wait_for(lambda: self.jobs.get(other_id)["status"] == "completed")
        self.assertEqual(self.jobs.get(other_id)["report"]["text"], other)

    def test_timeout_retries_then_records_failures_and_rejects_late_result(self):
        gate = threading.Event()
        def slow(run):
            gate.wait(2)
            return {"status": "completed", "text": "tardío"}
        self.jobs = LocalJobs(self.service.store, slow, lease_seconds=.05, interval=.01)
        job = self.jobs.start(self.run)
        wait_for(lambda: self.jobs.get(job["id"])["status"] == "failed")
        gate.set()
        time.sleep(.05)
        self.assertEqual(self.jobs.get(job["id"])["status"], "failed")
        self.assertEqual(self.service.get(self.run)["investigations"], [])
        with self.service.store.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM local_job_failures WHERE job_id=?", (job["id"],)).fetchone()[0], 2)

    def test_failure_destination_and_manual_recovery(self):
        healthy = threading.Event()
        def investigate(run):
            if not healthy.is_set():
                raise RuntimeError("simulado")
            return {"status": "completed", "text": "recuperado"}
        self.jobs = LocalJobs(self.service.store, investigate, interval=.01)
        job = self.jobs.start(self.run)
        wait_for(lambda: self.jobs.get(job["id"])["status"] == "failed")
        healthy.set()
        self.jobs.retry(job["id"])
        result = wait_for(lambda: (j if (j := self.jobs.get(job["id"]))["status"] == "completed" else None))
        self.assertEqual(result["report"]["text"], "recuperado")
        self.assertEqual(len(self.service.get(self.run)["investigations"]), 1)

    def test_restart_recovers_abandoned_expired_job(self):
        self.jobs = LocalJobs(self.service.store, lambda run: {"status": "completed", "text": "restaurado"}, interval=.01)
        self.jobs.close()
        with self.service.store.connect() as db:
            db.execute("INSERT INTO local_jobs(id,run_id,status,attempts,token,lease_until) VALUES (?,?, 'processing',1,'old',?)", ("abandoned", self.run, time.time() - 1))
        self.jobs = LocalJobs(self.service.store, lambda run: {"status": "completed", "text": "restaurado"}, interval=.01)
        result = wait_for(lambda: (j if (j := self.jobs.get("abandoned"))["status"] == "completed" else None))
        self.assertEqual(result["attempts"], 2)
        with self.service.store.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM local_job_failures WHERE job_id='abandoned'").fetchone()[0], 1)

    def test_worker_slot_remains_occupied_after_timeout(self):
        gate = threading.Event()
        started = []
        def slow(run):
            started.append(run)
            gate.wait(2)
            return {"status": "completed", "text": run}
        self.jobs = LocalJobs(self.service.store, slow, lease_seconds=.05, interval=.01, max_workers=1)
        job = self.jobs.start(self.run)
        wait_for(lambda: self.jobs.get(job["id"])["status"] == "pending" and len(started) == 1)
        time.sleep(.08)
        self.assertEqual(len(started), 1)
        gate.set()
        wait_for(lambda: self.jobs.get(job["id"])["status"] == "completed")
        self.assertEqual(len(started), 2)

    def test_active_capacity_and_manual_retry_budget(self):
        gate = threading.Event()
        def fails(run):
            gate.wait(2)
            raise RuntimeError("fallo")
        self.jobs = LocalJobs(self.service.store, fails, interval=.01, max_workers=1, max_active=1)
        job = self.jobs.start(self.run)
        other = self.service.run("price_scale", 50)["run_id"]
        with self.assertRaises(LimitError):
            self.jobs.start(other)
        self.assertEqual(self.jobs.start(self.run)["id"], job["id"])
        gate.set()
        wait_for(lambda: self.jobs.get(job["id"])["status"] == "failed")
        self.jobs.retry(job["id"])
        wait_for(lambda: self.jobs.get(job["id"])["status"] == "failed")
        with self.assertRaises(LimitError):
            self.jobs.retry(job["id"])
        self.assertEqual(self.jobs.start(self.run)["id"], job["id"])
