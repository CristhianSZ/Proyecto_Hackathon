import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from silencio.web import make_server


class WebTests(unittest.TestCase):
    def test_http_flow(self):
        with tempfile.TemporaryDirectory() as directory:
            server = make_server("127.0.0.1", 0, Path(directory) / "runs.sqlite")
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with urlopen(base + "/") as response:
                    self.assertIn("SILENCIO CERO", response.read().decode())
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
