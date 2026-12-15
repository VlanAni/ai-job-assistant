import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


class DeliveryState:
    def __init__(self, connection, destination, source):
        self.connection = connection
        self.destination = destination.rstrip("/")
        self.source = source

    @classmethod
    @contextmanager
    def open(cls, path, destination, source):
        path = Path(path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path, timeout=15)) as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS delivered_vacancies (
                    destination TEXT NOT NULL,
                    source TEXT NOT NULL,
                    external_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    confirmed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (destination, source, external_id)
                )"""
            )
            yield cls(connection, destination, source)

    def contains(self, external_id):
        return self.connection.execute(
            "SELECT 1 FROM delivered_vacancies WHERE destination=? AND source=? AND external_id=?",
            (self.destination, self.source, str(external_id)),
        ).fetchone() is not None

    def confirm(self, batch):
        with self.connection:
            self.connection.executemany(
                """INSERT INTO delivered_vacancies (destination, source, external_id, payload)
                   VALUES (?, ?, ?, ?) ON CONFLICT (destination, source, external_id) DO NOTHING""",
                ((self.destination, self.source, item.external_id,
                  item.model_dump_json(by_alias=True, exclude_none=True)) for item in batch),
            )
