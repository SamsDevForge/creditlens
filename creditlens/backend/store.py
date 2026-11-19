"""Local SQLite storage with workspace isolation and expiring normalized records."""
import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


class Store:
    def __init__(self, directory: Path, ttl: int = 86400):
        directory.mkdir(parents=True, exist_ok=True)
        self.path, self.ttl = directory / "workspace.sqlite3", ttl
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS statements (id TEXT PRIMARY KEY, owner TEXT NOT NULL, created REAL NOT NULL, body TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS statements_owner ON statements(owner)")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute("PRAGMA secure_delete = ON")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def cleanup(self):
        with self.connect() as db:
            db.execute("DELETE FROM statements WHERE created < ?", (time.time() - self.ttl,))

    def list(self, owner):
        self.cleanup()
        with self.connect() as db:
            rows = db.execute("SELECT body FROM statements WHERE owner = ? ORDER BY created DESC", (owner,)).fetchall()
        return [self.brief(json.loads(r[0])) for r in rows]

    @staticmethod
    def brief(report):
        return {k: v for k, v in report.items() if k not in {"transactions", "flags", "categories", "monthly", "review", "quality", "recurring"}}

    def add(self, owner, report):
        self.cleanup()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            count = db.execute("SELECT COUNT(*) FROM statements WHERE owner = ?", (owner,)).fetchone()[0]
            if count >= 20:
                raise ValueError("This workspace holds at most 20 statements. Delete an old statement first.")
            report = {**report, "id": secrets.token_urlsafe(18), "created_at": time.time(), "expires_at": time.time() + self.ttl}
            db.execute("INSERT INTO statements VALUES (?, ?, ?, ?)",
                       (report["id"], owner, report["created_at"], json.dumps(report, allow_nan=False)))
        return report

    def get(self, owner, statement_id):
        self.cleanup()
        with self.connect() as db:
            row = db.execute("SELECT body FROM statements WHERE owner = ? AND id = ?", (owner, statement_id)).fetchone()
        return json.loads(row[0]) if row else None

    def delete(self, owner, statement_id=None):
        with self.connect() as db:
            if statement_id:
                cursor = db.execute("DELETE FROM statements WHERE owner = ? AND id = ?", (owner, statement_id))
            else:
                cursor = db.execute("DELETE FROM statements WHERE owner = ?", (owner,))
            return cursor.rowcount
