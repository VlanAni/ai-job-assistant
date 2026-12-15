import pytest

from src.storage.sqlite_store import SQLiteStorage


@pytest.mark.asyncio
async def test_sqlite_storage_lifecycle(tmp_path):
    db_file = str(tmp_path / "test_state.sqlite")
    storage = SQLiteStorage(db_file)
    await storage.init_db()

    assert await storage.is_seen("155983") is False
    assert await storage.get_all_seen_ids() == set()

    await storage.mark_seen_batch(["155983", "156110"])
    assert await storage.is_seen("155983") is True
    assert await storage.is_seen("156110") is True
    assert await storage.is_seen("999999") is False

    seen_ids = await storage.get_all_seen_ids()
    assert seen_ids == {"155983", "156110"}

    await storage.mark_seen_batch(["155983"])
    assert await storage.get_all_seen_ids() == {"155983", "156110"}

    await storage.close()
