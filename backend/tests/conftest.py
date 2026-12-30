import warnings

import pytest

warnings.filterwarnings("ignore", message=".*httpx.*")

from fastapi.testclient import TestClient  # noqa: E402

from app import ideas, main  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Cliente con almacenamiento temporal: los tests no tocan backend/data."""
    data = tmp_path / "data"
    (data / "ideas").mkdir(parents=True)
    monkeypatch.setattr(main, "DATA", data)
    monkeypatch.setattr(ideas, "IDEAS", data / "ideas")
    return TestClient(main.app)


@pytest.fixture()
def idea(client):
    r = client.post("/api/generate/thrash", json={"candidates": 2, "bars_per_riff": 4})
    assert r.status_code == 200
    return r.json()


def bar_ticks(measure):
    return sum(b["ticks"] for b in measure["beats"])
