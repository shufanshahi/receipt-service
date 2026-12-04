import pytest
from fastapi.testclient import TestClient

from app import db, main, services


@pytest.fixture(autouse=True)
def no_llm_calls(monkeypatch):
    """Tests never call a real API, even if the developer has a key set."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


@pytest.fixture
def output_dir(tmp_path, monkeypatch):
    """Send generated files to a temporary folder."""
    folder = tmp_path / "output"
    folder.mkdir()
    monkeypatch.setattr(services, "OUTPUT_DIR", folder)
    monkeypatch.setattr(main, "OUTPUT_DIR", folder)
    return folder


@pytest.fixture
def client(tmp_path, monkeypatch, output_dir):
    """API client that never touches the real database or output folder."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "receipts.db")
    with TestClient(main.app) as test_client:
        yield test_client
