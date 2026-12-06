"""SQLite-backed, module-scoped JSON storage and transactional updates."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.execute('CREATE TABLE IF NOT EXISTS kv (namespace TEXT, key TEXT, value TEXT NOT NULL, PRIMARY KEY(namespace,key))')
            db.execute('CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, username TEXT NOT NULL, expires INTEGER NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, actor TEXT, action TEXT NOT NULL, target TEXT, ip TEXT, ok INTEGER NOT NULL)')

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=15)
        try:
            db.execute('BEGIN IMMEDIATE')
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def scope(self, namespace):
        return Namespace(self, namespace)

class Namespace:
    def __init__(self, store, name):
        self.store, self.name = store, name

    def get(self, key, default=None):
        with self.store.transaction() as db:
            row = db.execute('SELECT value FROM kv WHERE namespace=? AND key=?',(self.name,key)).fetchone()
            return json.loads(row[0]) if row else default

    def set(self, key, value):
        return self.update(key, lambda _: value)

    def update(self, key, fn, default=None):
        with self.store.transaction() as db:
            row = db.execute('SELECT value FROM kv WHERE namespace=? AND key=?',(self.name,key)).fetchone()
            value = fn(json.loads(row[0]) if row else default)
            db.execute('INSERT INTO kv VALUES (?,?,?) ON CONFLICT(namespace,key) DO UPDATE SET value=excluded.value',(self.name,key,json.dumps(value,allow_nan=False)))
            return value

    def delete(self,key):
        with self.store.transaction() as db:
            db.execute('DELETE FROM kv WHERE namespace=? AND key=?',(self.name,key))

    def items(self):
        """Return every key/value pair of the namespace as a dict."""
        with self.store.transaction() as db:
            rows = db.execute('SELECT key, value FROM kv WHERE namespace=?',(self.name,)).fetchall()
        return {key: json.loads(value) for key, value in rows}
