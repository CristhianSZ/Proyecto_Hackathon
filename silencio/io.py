"""Carga de archivos de registros CSV y JSON."""

import csv
import io
import json
from pathlib import Path


def load_records(path):
    path = Path(path)
    if path.stat().st_size > 5 * 1024 * 1024:
        raise ValueError("El archivo supera los 5 MB")
    return parse_records(path.read_bytes(), path.suffix)


def parse_records(data, suffix):
    """Valida bytes sin depender del lugar donde se almacenó el archivo."""
    if len(data) > 5 * 1024 * 1024:
        raise ValueError("El archivo supera los 5 MB")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("El archivo debe estar codificado en UTF-8") from exc
    if suffix.lower() == ".csv":
        reader = csv.DictReader(io.StringIO(text, newline=""))
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("El CSV requiere encabezados únicos")
        rows = list(reader)
    elif suffix.lower() == ".json":
        rows = json.loads(text)
    else:
        raise ValueError("El archivo debe ser CSV o JSON")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("El archivo debe contener una lista de registros")
    if len(rows) > 5000:
        raise ValueError("El archivo supera los 5000 registros")
    return rows
