import tempfile
from pathlib import Path

from state import DeliveryState


def test_delivery_state_persists_confirmed_ids_and_ignores_duplicates():
    with tempfile.TemporaryDirectory() as directory:
        db_path = Path(directory) / "state.sqlite"

        with DeliveryState.open(db_path, "http://backend.test/api/v1", "hh") as state:
            assert state.contains("101") is False
            state.confirm_batch(["101", "102"])
            state.confirm_batch(["102", "103"])
            assert state.contains("101") is True
            assert state.contains("103") is True

        with DeliveryState.open(db_path, "http://backend.test/api/v1", "hh") as state:
            assert state.contains("101") is True
            assert state.contains("102") is True
            assert state.contains("103") is True
            assert state.count() == 3


def test_delivery_state_scopes_ids_by_destination_and_source():
    with tempfile.TemporaryDirectory() as directory:
        db_path = Path(directory) / "state.sqlite"

        with DeliveryState.open(db_path, "http://backend-a.test/api/v1", "hh") as state:
            state.confirm_batch(["101"])

        with DeliveryState.open(db_path, "http://backend-b.test/api/v1", "hh") as state:
            assert state.contains("101") is False

        with DeliveryState.open(db_path, "http://backend-a.test/api/v1", "telegram") as state:
            assert state.contains("101") is False

