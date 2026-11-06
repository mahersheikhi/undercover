import pytest
from fastapi.testclient import TestClient

from backend import storage
from backend.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "undercover-agent-test.sqlite3")
    with TestClient(app) as test_client:
        yield test_client
