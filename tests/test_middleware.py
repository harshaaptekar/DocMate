from fastapi.testclient import TestClient


def test_request_id_generated_and_echoed(client: TestClient) -> None:
    response = client.get("/healthz")
    assert len(response.headers["X-Request-ID"]) == 32


def test_safe_incoming_request_id_is_reused(client: TestClient) -> None:
    response = client.get("/healthz", headers={"X-Request-ID": "trace-abc-12345"})
    assert response.headers["X-Request-ID"] == "trace-abc-12345"


def test_unsafe_incoming_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/healthz", headers={"X-Request-ID": "bad id\nwith newline"})
    assert response.headers["X-Request-ID"] != "bad id\nwith newline"
    assert len(response.headers["X-Request-ID"]) == 32


def test_security_headers_present(client: TestClient) -> None:
    headers = client.get("/healthz").headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert "Strict-Transport-Security" not in headers  # only in prod


def test_docs_page_has_no_strict_csp(client: TestClient) -> None:
    response = client.get("/docs")
    assert response.status_code == 200
    assert "Content-Security-Policy" not in response.headers


def test_cors_preflight_allows_configured_origin(client: TestClient) -> None:
    response = client.options(
        "/healthz",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_rate_limit_returns_429_with_standard_error(client: TestClient) -> None:
    statuses = [client.get("/items/1").status_code for _ in range(6)]
    assert statuses == [200] * 5 + [429]

    response = client.get("/items/1")
    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) >= 1
    assert response.headers["RateLimit-Remaining"] == "0"
    error = response.json()["error"]
    assert error["code"] == "rate_limited"
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"  # outer middleware still ran


def test_allowed_response_reports_remaining_tokens(client: TestClient) -> None:
    assert client.get("/items/1").headers["RateLimit-Remaining"] == "4"
