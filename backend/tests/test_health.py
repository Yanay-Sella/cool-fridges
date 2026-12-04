def test_health_reports_ok_and_creates_db(client, tmp_path):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}
    assert (tmp_path / "test.db").exists()
