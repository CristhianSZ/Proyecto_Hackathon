"""Carga de archivos de registros CSV y JSON."""

import csv
import json
from pathlib import Path


def load_records(path):
    path = Path(path)
    if path.stat().st_size > 5 * 1024 * 1024:
        raise ValueError("El archivo supera los 5 MB")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix.lower() == ".csv":
            reader = csv.DictReader(stream)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError("El CSV requiere encabezados únicos")
            rows = list(reader)
        elif path.suffix.lower() == ".json":
            rows = json.load(stream)
        else:
            raise ValueError("El archivo debe ser CSV o JSON")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("El archivo debe contener una lista de registros")
    if len(rows) > 5000:
        raise ValueError("El archivo supera los 5000 registros")
    return rows
