"""Servidor de demo local con una base de datos separada para la grabación."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from silencio.web import make_server

if __name__ == "__main__":
    server = make_server(port=8765, database=ROOT / "demo-video" / "diagnostics" / "demo.sqlite")
    try:
        server.serve_forever()
    finally:
        server.server_close()
