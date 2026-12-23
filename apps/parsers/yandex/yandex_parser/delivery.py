import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


class Delivery:
    def __init__(self, client, db):
        self.client = client
        self.db = db
        self.destination = str(client.base_url).rstrip("/")
        self.inserted = 0
        self.ignored = 0

    @classmethod
    @contextmanager
    def open(cls, client, path):
        path = Path(path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path, timeout=15)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS delivered_vacancies (
                destination TEXT NOT NULL, external_id TEXT NOT NULL, payload TEXT NOT NULL,
                confirmed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (destination, external_id))""")
            yield cls(client, db)

    def contains(self, identifier):
        return self.db.execute(
            "SELECT 1 FROM delivered_vacancies WHERE destination = ? AND external_id = ?",
            (self.destination, identifier),
        ).fetchone() is not None

    async def send(self, batch):
        response = await self.client.post("vacancies/batch", json={"vacancies": batch})
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError(f"Unexpected backend status {response.status_code}")
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("Expected a batch acknowledgement object")
        counts = [data.get(key) for key in ("inserted", "ignored")]
        if any(type(n) is not int or n < 0 for n in counts) or sum(counts) != len(batch):
            raise ValueError("Backend did not acknowledge the full batch")
        self.inserted += data["inserted"]
        self.ignored += data["ignored"]
        with self.db:
            self.db.executemany(
                """INSERT INTO delivered_vacancies (destination, external_id, payload)
                   VALUES (?, ?, ?) ON CONFLICT (destination, external_id) DO NOTHING""",
                ((self.destination, row["external_id"], json.dumps(row, ensure_ascii=False)) for row in batch),
            )
