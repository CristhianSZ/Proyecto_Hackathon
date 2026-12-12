"""Valida archivos desde otros pipelines mediante una interfaz de línea de comandos."""

import argparse
import json
import sys
from pathlib import Path

from silencio.engine import evaluate
from silencio.io import load_records


def main():
    parser = argparse.ArgumentParser(description="Validar un lote contra una fuente de referencia")
    parser.add_argument("source", help="Referencia CSV o JSON")
    parser.add_argument("output", help="Lote procesado CSV o JSON")
    parser.add_argument("--policy", required=True, help="Archivo JSON con configuración de controles")
    args = parser.parse_args()
    try:
        policy = json.loads(Path(args.policy).read_text(encoding="utf-8"))
        result = evaluate(load_records(args.source), load_records(args.output), policy)
    except (OSError, ValueError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["status"] == "retained" else 0


if __name__ == "__main__":
    raise SystemExit(main())
