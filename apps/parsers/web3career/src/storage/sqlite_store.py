import logging
from datetime import UTC, datetime
from pathlib import Path

import aiosqlite

from src.storage.base import BaseStorage

logger = logging.getLogger(__name__)


class SQLiteStorage(BaseStorage):
    def __init__(self, db_path: str = "data/state.sqlite") -> None:
        self.db_path = db_path
        self._db: aiosqlite.Connection | None = None

    async def _get_conn(self) -> aiosqlite.Connection:
        if self._db is None:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            self._db = await aiosqlite.connect(self.db_path)
            await self._db.execute("PRAGMA journal_mode=WAL;")
        return self._db

    async def init_db(self) -> None:
        db = await self._get_conn()
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS seen_vacancies (
                external_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL
            );
            """
        )
        await db.commit()

    async def is_seen(self, external_id: str) -> bool:
        db = await self._get_conn()
        async with db.execute(
            "SELECT 1 FROM seen_vacancies WHERE external_id = ? LIMIT 1;",
            (external_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return row is not None

    async def get_all_seen_ids(self) -> set[str]:
        db = await self._get_conn()
        async with db.execute("SELECT external_id FROM seen_vacancies;") as cursor:
            rows = await cursor.fetchall()
            return {row[0] for row in rows}

    async def mark_seen_batch(self, external_ids: list[str]) -> None:
        if not external_ids:
            return
        db = await self._get_conn()
        now_str = datetime.now(UTC).isoformat()
        records = [(eid, now_str) for eid in external_ids]
        await db.executemany(
            """
            INSERT OR IGNORE INTO seen_vacancies (external_id, created_at)
            VALUES (?, ?);
            """,
            records,
        )
        await db.commit()

    async def close(self) -> None:
        if self._db is not None:
            await self._db.close()
            self._db = None
