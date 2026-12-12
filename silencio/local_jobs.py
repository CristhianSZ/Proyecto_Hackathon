"""Trabajos locales persistentes; el servidor local no ofrece aislamiento multiusuario."""

import json
import logging
import threading
import time
import uuid


class LocalJobs:
    def __init__(self, store, investigate, lease_seconds=180, interval=0.5):
        self.store, self.investigate = store, investigate
        self.lease_seconds, self.interval = lease_seconds, interval
        self.stop_event = threading.Event()
        with store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS local_jobs (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, token TEXT, lease_until REAL, report TEXT)")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS local_active_run ON local_jobs(run_id) WHERE status IN ('pending', 'processing')")
            db.execute("CREATE TABLE IF NOT EXISTS local_job_failures (id INTEGER PRIMARY KEY, job_id TEXT NOT NULL, attempt INTEGER NOT NULL, reason TEXT NOT NULL, created REAL NOT NULL)")
        self.monitor = threading.Thread(target=self._monitor, daemon=True)
        self.monitor.start()

    def close(self):
        self.stop_event.set()
        self.monitor.join(timeout=2)

    def start(self, run_id):
        run = self.store.get(run_id)
        if not run or not run.get("findings"):
            raise ValueError("La ejecución no existe o no tiene hallazgos")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT id FROM local_jobs WHERE run_id=? AND status IN ('pending','processing')", (run_id,)).fetchone()
            job_id = row[0] if row else str(uuid.uuid4())
            if not row:
                db.execute("INSERT INTO local_jobs(id,run_id,status) VALUES (?,?,'pending')", (job_id, run_id))
        return self.get(job_id)

    def get(self, job_id):
        with self.store.connect() as db:
            row = db.execute("SELECT id,run_id,status,attempts,report FROM local_jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            return None
        return dict(zip(("id", "run_id", "status", "attempts", "report"), (*row[:4], json.loads(row[4]) if row[4] else None)))

    def latest(self, run_id):
        with self.store.connect() as db:
            row = db.execute("SELECT id FROM local_jobs WHERE run_id=? ORDER BY rowid DESC LIMIT 1", (run_id,)).fetchone()
        return self.get(row[0]) if row else None

    def retry(self, job_id):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT run_id,status FROM local_jobs WHERE id=?", (job_id,)).fetchone()
            if not row or row[1] != "failed":
                raise ValueError("Solo se puede reintentar una investigación fallida")
            if db.execute("SELECT 1 FROM local_jobs WHERE run_id=? AND status IN ('pending','processing')", (row[0],)).fetchone():
                raise ValueError("Ya hay una investigación activa para esta ejecución")
            db.execute("UPDATE local_jobs SET status='pending',attempts=0,report=NULL WHERE id=?", (job_id,))
        return self.get(job_id)

    def _failure(self, db, job_id, attempt, reason):
        db.execute("INSERT INTO local_job_failures(job_id,attempt,reason,created) VALUES (?,?,?,?)", (job_id, attempt, reason, time.time()))
        db.execute("UPDATE local_jobs SET status=?,token=NULL,lease_until=NULL WHERE id=?", ("pending" if attempt < 2 else "failed", job_id))

    def _tick(self):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for job_id, attempt in db.execute("SELECT id,attempts FROM local_jobs WHERE status='processing' AND lease_until < ?", (time.time(),)).fetchall():
                self._failure(db, job_id, attempt, "Tiempo de espera agotado")
            rows = db.execute("SELECT id,run_id FROM local_jobs WHERE status='pending'").fetchall()
            claimed = []
            for job_id, run_id in rows:
                token = str(uuid.uuid4())
                db.execute("UPDATE local_jobs SET status='processing', attempts=attempts+1, token=?, lease_until=? WHERE id=? AND status='pending'", (token, time.time()+self.lease_seconds, job_id))
                claimed.append((job_id, run_id, token))
        for args in claimed:
            threading.Thread(target=self._work, args=args, daemon=True).start()

    def _monitor(self):
        while not self.stop_event.is_set():
            try:
                self._tick()
            except Exception:
                logging.exception("Error en el supervisor de investigaciones locales")
            self.stop_event.wait(self.interval)

    def _work(self, job_id, run_id, token):
        try:
            report = self.investigate(run_id)
            if report.get("status") not in {"completed", "partial"}:
                raise RuntimeError("Investigación no disponible")
            error = None
        except Exception:
            report, error = None, "No se pudo completar la investigación"
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT attempts FROM local_jobs WHERE id=? AND status='processing' AND token=? AND lease_until>=?", (job_id, token, time.time())).fetchone()
            if not row:
                return
            if error:
                self._failure(db, job_id, row[0], error)
            else:
                payload = json.dumps(report, ensure_ascii=False)
                db.execute("INSERT INTO investigations(run_id,payload) VALUES (?,?)", (run_id, payload))
                db.execute("UPDATE local_jobs SET status=?,report=?,token=NULL,lease_until=NULL WHERE id=?", (report["status"], payload, job_id))
