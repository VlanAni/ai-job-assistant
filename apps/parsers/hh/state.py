import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path


class DeliveryState:
    def __init__(self, connection: sqlite3.Connection, destination: str, source: str) -> None:
        self._connection = connection
        self.destination = destination
        self.source = source

    @classmethod
    @contextmanager
    def open(
        cls,
        path: str | Path,
        destination: str,
        source: str,
    ) -> Iterator["DeliveryState"]:
        database = Path(path).expanduser()
        database.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(database, timeout=15)
        connection.execute("PRAGMA busy_timeout = 15000")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS delivered_vacancies (
                destination TEXT NOT NULL,
                source TEXT NOT NULL,
                external_id TEXT NOT NULL,
                confirmed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (destination, source, external_id)
            )
            """
        )
        connection.commit()
        state = cls(connection, destination, source)
        try:
            yield state
        except BaseException:
            connection.rollback()
            raise
        else:
            connection.commit()
        finally:
            connection.close()

    def contains(self, external_id: str) -> bool:
        row = self._connection.execute(
            """
            SELECT 1
            FROM delivered_vacancies
            WHERE destination = ? AND source = ? AND external_id = ?
            LIMIT 1
            """,
            (self.destination, self.source, external_id),
        ).fetchone()
        return row is not None

    def confirm_batch(self, external_ids: Iterable[str]) -> None:
        self._connection.executemany(
            """
            INSERT OR IGNORE INTO delivered_vacancies(destination, source, external_id)
            VALUES (?, ?, ?)
            """,
            [(self.destination, self.source, external_id) for external_id in external_ids],
        )
        self._connection.commit()

    def count(self) -> int:
        row = self._connection.execute(
            """
            SELECT COUNT(*)
            FROM delivered_vacancies
            WHERE destination = ? AND source = ?
            """,
            (self.destination, self.source),
        ).fetchone()
        return int(row[0])
