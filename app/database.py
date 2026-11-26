from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import RLock

from app.models import DownloadTask
from app.paths import DATABASE_PATH


class Database:
    def __init__(self, path: str | Path = DATABASE_PATH):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = RLock()
        self.initialize()

    @contextmanager
    def connect(self):
        with self.lock:
            connection = sqlite3.connect(self.path)
            connection.row_factory = sqlite3.Row
            try:
                yield connection
                connection.commit()
            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()

    def initialize(self):
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS downloads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    file_size INTEGER,
                    status TEXT NOT NULL DEFAULT 'queued',
                    download_type TEXT NOT NULL DEFAULT 'file',
                    start_time TEXT,
                    completion_time TEXT,
                    error TEXT,
                    checksum TEXT,
                    checksum_algorithm TEXT DEFAULT 'sha256',
                    format_id TEXT
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
            """)

    def create(self, task: DownloadTask) -> DownloadTask:
        with self.connect() as db:
            cursor = db.execute("""
                INSERT INTO downloads
                (url, filename, destination, file_size, status, download_type,
                 start_time, completion_time, error, checksum, checksum_algorithm, format_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (task.url, task.filename, task.destination, task.file_size,
                  task.status, task.download_type, task.start_time, task.completion_time,
                  task.error, task.checksum, task.checksum_algorithm, task.format_id))
            task.id = cursor.lastrowid
        return task

    def update(self, task: DownloadTask):
        with self.connect() as db:
            db.execute("""
                UPDATE downloads SET filename=?, destination=?, file_size=?, status=?,
                start_time=?, completion_time=?, error=?, checksum=?, checksum_algorithm=?, format_id=?
                WHERE id=?
            """, (task.filename, task.destination, task.file_size, task.status,
                  task.start_time, task.completion_time, task.error, task.checksum,
                  task.checksum_algorithm, task.format_id, task.id))

    def get(self, task_id: int) -> DownloadTask | None:
        with self.connect() as db:
            row = db.execute("SELECT * FROM downloads WHERE id=?", (task_id,)).fetchone()
        return self._task(row) if row else None

    def list(self, status: str | None = None) -> list[DownloadTask]:
        with self.connect() as db:
            if status:
                rows = db.execute("SELECT * FROM downloads WHERE status=? ORDER BY id DESC", (status,)).fetchall()
            else:
                rows = db.execute("SELECT * FROM downloads ORDER BY id DESC").fetchall()
        return [self._task(row) for row in rows]

    def delete(self, task_id: int):
        with self.connect() as db:
            db.execute("DELETE FROM downloads WHERE id=?", (task_id,))

    def set_setting(self, key: str, value: str):
        with self.connect() as db:
            db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        with self.connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    @staticmethod
    def _task(row: sqlite3.Row) -> DownloadTask:
        return DownloadTask(**{key: row[key] for key in row.keys()})
