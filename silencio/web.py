"""Servidor local para el laboratorio. No exponer a Internet."""

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from silencio.service import DemoService

ROOT = Path(__file__).resolve().parent.parent


def make_server(host="127.0.0.1", port=8000, database=ROOT / "data/runtime/runs.sqlite"):
    service = DemoService(database)

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, value, status=200):
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/api/overview":
                return self.send_json(service.overview())
            if path.startswith("/api/runs/"):
                run = service.get(path.removeprefix("/api/runs/"))
                return self.send_json(run or {"error": "Ejecución no encontrada"}, 200 if run else 404)
            files = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}
            if path not in files:
                return self.send_json({"error": "No encontrado"}, 404)
            file = ROOT / "web" / files[path]
            body = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(file.name)[0] + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            try:
                if self.headers.get_content_type() != "application/json":
                    return self.send_json({"error": "Se requiere application/json"}, 415)
                length = int(self.headers.get("Content-Length", "0"))
                if length < 0 or length > 10000:
                    raise ValueError("Solicitud demasiado grande")
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError("Se requiere un objeto JSON")
                path = urlparse(self.path).path
                if path == "/api/runs":
                    return self.send_json(service.run(data.get("scenario", "clean"), int(data.get("percent", 0)), data.get("run_id")), 201)
                if path.startswith("/api/investigate/"):
                    return self.send_json(service.investigate(path.removeprefix("/api/investigate/")))
                if path.startswith("/api/resolve/"):
                    return self.send_json(service.resolve(path.removeprefix("/api/resolve/"), data.get("note")))
                return self.send_json({"error": "No encontrado"}, 404)
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                return self.send_json({"error": str(exc)}, 400)

    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    print("SILENCIO CERO disponible en http://127.0.0.1:8000", flush=True)
    make_server().serve_forever()
