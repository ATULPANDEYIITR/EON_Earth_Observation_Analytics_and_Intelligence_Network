import pytest

from src.eon.repository import ObservationStore


def test_store_persists_and_reopens(tmp_path, observation):
    path = tmp_path / "observations.json"
    store = ObservationStore(path, seed_data=False)
    assert store.add_many([observation]) == (1, 0)
    assert ObservationStore(path, seed_data=False).get(observation.id) is not None


def test_store_skips_existing_ids(tmp_path, observation):
    store = ObservationStore(tmp_path / "observations.json", seed_data=False)
    store.add_many([observation])
    assert store.add_many([observation]) == (0, 1)


def test_duplicate_ids_in_batch_are_atomic(tmp_path, observation):
    store = ObservationStore(tmp_path / "observations.json", seed_data=False)
    with pytest.raises(ValueError):
        store.add_many([observation, observation])
    assert store.list() == []


def test_corrupt_store_is_not_overwritten(tmp_path):
    path = tmp_path / "observations.json"
    path.write_text("{bad", encoding="utf-8")
    with pytest.raises(RuntimeError):
        ObservationStore(path)
    assert path.read_text(encoding="utf-8") == "{bad"
