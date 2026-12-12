"""Registro transaccional local de ejecuciones y publicación."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS runs (run_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS published (id INTEGER PRIMARY KEY CHECK(id=1), run_id TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS investigations (id INTEGER PRIMARY KEY, run_id TEXT NOT NULL, payload TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS resolutions (run_id TEXT PRIMARY KEY, note TEXT NOT NULL, created TEXT NOT NULL)")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def record(self, run_id, result):
        if result.get("status") not in {"approved", "retained"}:
            raise ValueError("Estado de ejecución inválido")
        payload = json.dumps(result, ensure_ascii=False, sort_keys=True)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT payload, created FROM runs WHERE run_id=?", (run_id,)).fetchone()
            if existing:
                if existing[0] != payload:
                    raise ValueError("El identificador ya corresponde a otro resultado")
                return {**json.loads(existing[0]), "created_at": existing[1]}
            created = datetime.now(timezone.utc).isoformat()
            db.execute("INSERT INTO runs VALUES (?, ?, ?)",
                       (run_id, payload, created))
            if result["status"] == "approved":
                db.execute("INSERT INTO published VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET run_id=excluded.run_id", (run_id,))
        return {**result, "created_at": created}

    def get(self, run_id):
        with self.connect() as db:
            row = db.execute("SELECT payload, created FROM runs WHERE run_id=?", (run_id,)).fetchone()
            reports = db.execute("SELECT payload FROM investigations WHERE run_id=? ORDER BY id", (run_id,)).fetchall()
            resolution = db.execute("SELECT note FROM resolutions WHERE run_id=?", (run_id,)).fetchone()
        if not row:
            return None
        result = json.loads(row[0])
        result["created_at"] = row[1]
        result["investigations"] = [json.loads(report[0]) for report in reports]
        result["resolution"] = resolution[0] if resolution else None
        return result

    def resolve(self, run_id, note):
        with self.connect() as db:
            db.execute("INSERT INTO resolutions VALUES (?, ?, ?) ON CONFLICT(run_id) DO UPDATE SET note=excluded.note, created=excluded.created",
                       (run_id, note, datetime.now(timezone.utc).isoformat()))

    def record_investigation(self, run_id, report):
        with self.connect() as db:
            db.execute("INSERT INTO investigations (run_id, payload) VALUES (?, ?)",
                       (run_id, json.dumps(report, ensure_ascii=False)))

    def latest_published(self):
        with self.connect() as db:
            row = db.execute("SELECT runs.payload FROM runs JOIN published ON runs.run_id=published.run_id WHERE published.id=1").fetchone()
        return json.loads(row[0]) if row else None

    def list_runs(self):
        with self.connect() as db:
            rows = db.execute("SELECT run_id, payload, created FROM runs ORDER BY created DESC LIMIT 100").fetchall()
        return [{"run_id": run_id, "status": json.loads(payload)["status"], "created": created}
                for run_id, payload, created in rows]
