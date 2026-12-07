from pathlib import Path

import aiosqlite

from src.storage.base import BaseStateStore


class SqliteStateStore(BaseStateStore):
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self.db_path)
        await self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS checkpoints (
                key TEXT PRIMARY KEY,
                checkpoint INTEGER NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        await self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS seen_jobs (
                job_id TEXT PRIMARY KEY,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        await self._db.commit()

    async def get_checkpoint(self, key: str = "hirify") -> int:
        if self._db is None:
            raise RuntimeError("Database not initialized")
        async with self._db.execute(
            "SELECT checkpoint FROM checkpoints WHERE key = ?", (key,)
        ) as cursor:
            row = await cursor.fetchone()
            if row is not None:
                return int(row[0])
            return 0

    async def commit_checkpoint(self, key: str, checkpoint: int) -> None:
        if self._db is None:
            raise RuntimeError("Database not initialized")
        await self._db.execute(
            """
            INSERT INTO checkpoints (key, checkpoint, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(key) DO UPDATE SET
                checkpoint = excluded.checkpoint,
                updated_at = CURRENT_TIMESTAMP
            """,
            (key, checkpoint),
        )
        await self._db.commit()

    async def is_job_seen(self, job_id: str) -> bool:
        if self._db is None:
            raise RuntimeError("Database not initialized")
        async with self._db.execute(
            "SELECT 1 FROM seen_jobs WHERE job_id = ?", (job_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return row is not None

    async def mark_job_seen(self, job_id: str) -> None:
        if self._db is None:
            raise RuntimeError("Database not initialized")
        await self._db.execute("INSERT OR IGNORE INTO seen_jobs (job_id) VALUES (?)", (job_id,))
        await self._db.commit()

    async def close(self) -> None:
        if self._db is not None:
            await self._db.close()
            self._db = None
