import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from silencio.web import make_server


class WebTests(unittest.TestCase):
    def test_async_recovery_over_http(self):
        healthy = threading.Event()
        def investigator(run_id):
            if not healthy.is_set():
                raise RuntimeError("fallo simulado")
            return {"status": "completed", "text": run_id}
        with tempfile.TemporaryDirectory() as directory:
            server = make_server("127.0.0.1", 0, Path(directory) / "runs.sqlite", investigator=investigator, job_interval=.01)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"
            def post(path, body):
                request = Request(base + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
                with urlopen(request) as response:
                    return json.load(response)
            def wait_status(job_id, status):
                for _ in range(200):
                    with urlopen(base + "/api/jobs/" + job_id) as response:
                        job = json.load(response)
                    if job["status"] == status:
                        return job
                    time.sleep(.01)
                self.fail("Estado no alcanzado: " + status)
            try:
                run = post("/api/runs", {"scenario": "missing", "percent": 50})
                job = post("/api/jobs", {"run_id": run["run_id"]})
                wait_status(job["id"], "failed")
                healthy.set()
                post("/api/jobs/" + job["id"] + "/retry", {})
                result = wait_status(job["id"], "completed")
                self.assertEqual(result["report"]["text"], run["run_id"])
                with urlopen(base + "/api/runs/" + run["run_id"] + "/job") as response:
                    self.assertEqual(json.load(response)["id"], job["id"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_http_flow(self):
        with tempfile.TemporaryDirectory() as directory:
            server = make_server("127.0.0.1", 0, Path(directory) / "runs.sqlite")
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with urlopen(base + "/") as response:
                    self.assertIn("SILENCIO CERO", response.read().decode())
                with self.assertRaises(HTTPError) as missing:
                    urlopen(base + "/ruta-inexistente")
                self.assertEqual(missing.exception.code, 404)
                self.assertIn("Volver al inicio", missing.exception.read().decode())
                with self.assertRaises(HTTPError) as missing_api:
                    urlopen(base + "/api/inexistente")
                self.assertEqual(json.load(missing_api.exception)["error"], "No encontrado")
                request = Request(base + "/api/runs", data=json.dumps({"scenario": "missing", "percent": 50}).encode(),
                                  headers={"Content-Type": "application/json"}, method="POST")
                with urlopen(request) as response:
                    result = json.load(response)
                self.assertEqual(result["status"], "retained")
                with urlopen(base + "/api/runs/" + result["run_id"]) as response:
                    self.assertEqual(json.load(response)["run_id"], result["run_id"])
                bad_request = Request(base + "/api/runs", data=b'{"scenario":"clean"}',
                                      headers={"Content-Type": "text/plain"}, method="POST")
                with self.assertRaises(HTTPError) as error:
                    urlopen(bad_request)
                self.assertEqual(error.exception.code, 415)
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_bench_over_http_compares_runs_and_rejects_bad_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            server = make_server("127.0.0.1", 0, Path(directory) / "runs.sqlite")
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"
            def post(body):
                request = Request(base + "/api/bench", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
                with urlopen(request) as response:
                    return json.load(response)
            try:
                first = post({})
                self.assertEqual(first["summary"]["missed"], 0)
                self.assertEqual(first["changes"], [])
                second = post({"policy": {"min_coverage": 0.99}})
                self.assertTrue(second["changes"])
                with urlopen(base + "/api/bench/catalog") as response:
                    self.assertEqual(json.load(response)["version"], 1)
                with self.assertRaises(HTTPError) as error:
                    post({"policy": {"max_age_hours": 1}})
                self.assertEqual(error.exception.code, 400)
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
