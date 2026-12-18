def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "Andaaz Se API"
    assert body["repository_backend"] == "local"
    assert "timestamp" in body
