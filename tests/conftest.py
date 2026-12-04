import pytest
from fastapi.testclient import TestClient

from app import db, main, services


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
