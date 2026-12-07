from pathlib import Path

import pytest

from src.storage.sqlite_store import SqliteStateStore


@pytest.mark.asyncio
async def test_sqlite_state_store_lifecycle(tmp_path: Path) -> None:
    db_path = tmp_path / "test_state.sqlite"
    store = SqliteStateStore(db_path)
    await store.initialize()

    initial = await store.get_checkpoint("hirify")
    assert initial == 0

    await store.commit_checkpoint("hirify", 1385920)
    saved = await store.get_checkpoint("hirify")
    assert saved == 1385920

    assert not await store.is_job_seen("1385920")
    await store.mark_job_seen("1385920")
    assert await store.is_job_seen("1385920")

    await store.close()
