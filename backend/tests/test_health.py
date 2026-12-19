from tests.conftest import assert_error


def test_health_ok(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}
    assert res.headers["content-type"].startswith("application/json")


def test_unknown_route_uses_error_format(client):
    assert_error(client.get("/api/does-not-exist"), 404, "NOT_FOUND")


def test_cors_allowed_origin(client):
    res = client.options(
        "/api/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_disallowed_origin(client):
    res = client.get("/api/health", headers={"Origin": "http://evil.example.com"})
    assert "access-control-allow-origin" not in res.headers
