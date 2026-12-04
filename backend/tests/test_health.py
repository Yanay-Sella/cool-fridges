from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_ok_and_creates_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DB_PATH", str(db_file))

    with TestClient(app) as client:  # the context manager runs the startup hook
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}
    assert db_file.exists()
