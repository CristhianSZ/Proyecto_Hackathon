import json
import unittest

from silencio.aws.investigation_store import InvestigationStore
from silencio.aws.investigation_worker import make_worker
from silencio.aws.panel_api import make_panel
from test_aws_investigation_store import FakeTable


class FakeIo:
    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def put(self, key, value):
        self.data[key] = value

    def recent(self, prefix, n):
        return [k for k in reversed(list(self.data)) if k.startswith(prefix)][:n]


def ev(method, path, owner="ana", body=None):
    return {"rawPath": path, "body": json.dumps(body) if body is not None else None,
            "requestContext": {"http": {"method": method}, "authorizer": {"jwt": {"claims": {"sub": owner}}}}}


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.io, self.store, self.queue, self.reports = FakeIo(), InvestigationStore(FakeTable()), [], {}
        self.panel = make_panel(self.store, self.io, lambda o, i: self.queue.append({"owner": o, "investigation_id": i}),
                                lambda o, i, k: self.reports[k], lambda: 100)

    def call(self, *a, **kw):
        r = self.panel(ev(*a, **kw))
        return r["statusCode"], json.loads(r["body"])

    def test_run_investigate_and_isolation(self):
        code, run = self.call("POST", "/api/runs", body={"scenario": "missing", "percent": 60})
        self.assertEqual((code, run["status"]), (201, "retained"))
        self.assertEqual(self.call("GET", "/api/overview")[1]["runs"][0]["run_id"], run["run_id"])
        self.assertEqual(self.call("GET", f"/api/runs/{run['run_id']}", "otra")[0], 404)
        code, job = self.call("POST", "/api/jobs", body={"run_id": run["run_id"]})
        self.assertEqual((code, job["status"]), (202, "pending"))
        self.call("POST", "/api/jobs", body={"run_id": run["run_id"]})  # idempotente
        self.assertEqual(len(self.queue), 2 - 1 + 1)  # reintento de despacho permitido mientras esté pendiente
        worker = make_worker(self.store, lambda o, rid: self.io.get(f"runs/{o}/{rid}.json"),
                             lambda r: {"status": "completed", "text": "ok"},
                             lambda o, i, t, rep: self.reports.setdefault(t + ".json", rep) and t + ".json", lambda: 100)
        worker(self.queue[0])
        self.assertEqual(self.call("GET", f"/api/jobs/{job['id']}")[1]["report"]["text"], "ok")
        self.assertEqual(self.call("GET", f"/api/runs/{run['run_id']}")[1]["investigations"][0]["text"], "ok")

    def test_clean_run_has_no_job_and_bad_input(self):
        _, run = self.call("POST", "/api/runs", body={"scenario": "clean", "percent": 0})
        self.assertEqual(run["status"], "approved")
        self.assertEqual(self.call("POST", "/api/jobs", body={"run_id": run["run_id"]})[0], 400)
        self.assertEqual(self.call("POST", "/api/runs", body={"scenario": "x", "percent": 1})[0], 400)
        self.assertEqual(self.call("GET", "/api/runs/zzz")[0], 400)

    def test_daily_quota_limits_runs_and_jobs(self):
        panel = make_panel(self.store, self.io, lambda o, i: None, lambda o, i, k: {}, lambda: 100, run_limit=2, job_limit=1)
        run = lambda: json.loads(panel(ev("POST", "/api/runs", body={"scenario": "missing", "percent": 60}))["body"])
        first, second = run(), run()
        self.assertEqual(panel(ev("POST", "/api/runs", body={"scenario": "clean", "percent": 0}))["statusCode"], 429)
        post = lambda r: panel(ev("POST", "/api/jobs", body={"run_id": r["run_id"]}))["statusCode"]
        self.assertEqual(post(first), 202)
        self.assertEqual(post(first), 202)  # repetir la misma investigación no consume cupo
        self.assertEqual(post(second), 429)

    def test_bench_runs_per_user_with_quota_and_comparison(self):
        panel = make_panel(self.store, self.io, lambda o, i: None, lambda o, i, k: {}, lambda: 100, bench_limit=3)
        call = lambda owner, body: panel(ev("POST", "/api/bench", owner, body))
        first = json.loads(call("ana", {})["body"])
        self.assertEqual((first["summary"]["missed"], first["changes"]), (0, []))
        second = json.loads(call("ana", {"policy": {"min_coverage": 0.99}})["body"])
        self.assertTrue(second["changes"])
        other = json.loads(call("otra", {})["body"])
        self.assertEqual(other["changes"], [])  # la última corrida es por usuario
        self.assertEqual(call("ana", {"policy": {"max_age_hours": 1}})["statusCode"], 400)
        self.assertEqual(call("ana", {})["statusCode"], 429)
        self.assertEqual(json.loads(panel(ev("GET", "/api/bench/catalog"))["body"])["version"], 1)

    def test_global_cap_protects_against_many_new_accounts(self):
        panel = make_panel(self.store, self.io, lambda o, i: None, lambda o, i, k: {}, lambda: 100, run_limit=50, global_run_limit=2)
        post = lambda owner: panel(ev("POST", "/api/runs", owner, {"scenario": "missing", "percent": 60}))["statusCode"]
        self.assertEqual([post("a"), post("b"), post("c")], [201, 201, 429])

    def test_resolution_requires_retained(self):
        _, run = self.call("POST", "/api/runs", body={"scenario": "missing", "percent": 60})
        code, out = self.call("POST", f"/api/resolve/{run['run_id']}", body={"note": " revisado "})
        self.assertEqual((code, out["resolution"]), (200, "revisado"))

    def test_published_result_survives_many_retained_runs_and_is_isolated(self):
        _, clean = self.call("POST", "/api/runs", body={"scenario": "clean", "percent": 0})
        for _ in range(11):
            self.assertEqual(self.call("POST", "/api/runs", body={"scenario": "missing", "percent": 60})[1]["status"], "retained")
        self.assertEqual(self.call("GET", "/api/overview")[1]["published"]["run_id"], clean["run_id"])
        self.assertIsNone(self.call("GET", "/api/overview", "otra")[1]["published"])
        _, corrected = self.call("POST", "/api/runs", body={"scenario": "clean", "percent": 0})
        self.assertEqual(self.call("GET", "/api/overview")[1]["published"]["run_id"], corrected["run_id"])

    def test_old_approved_completion_cannot_replace_newer_pointer(self):
        newer = "93a0ecdb-bf26-45a4-bc26-15b910489422"
        older = "93a0ecdb-bf26-45a4-bc26-15b910489423"
        self.assertTrue(self.store.publish("ana", newer, "2026-01-02T00:00:00+00:00"))
        self.assertFalse(self.store.publish("ana", older, "2026-01-01T00:00:00+00:00"))
        self.assertEqual(self.store.published("ana")["run_id"], newer)

    def test_failed_object_write_does_not_advance_publication(self):
        _, clean = self.call("POST", "/api/runs", body={"scenario": "clean", "percent": 0})
        def fail_write(key, value):
            raise RuntimeError("S3 no disponible")
        self.io.put = fail_write
        self.assertEqual(self.call("POST", "/api/runs", body={"scenario": "clean", "percent": 0})[0], 503)
        self.assertEqual(self.store.published("ana")["run_id"], clean["run_id"])


if __name__ == "__main__":
    unittest.main()
