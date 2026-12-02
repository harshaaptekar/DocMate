from fastapi.testclient import TestClient

from tests.conftest import AppFactory, StaticCheck


def test_healthz_is_ok(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_ok_when_all_checks_pass(client: TestClient) -> None:
    response = client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"][0]["name"] == "database"


def test_readyz_503_when_a_check_fails(make_app: AppFactory) -> None:
    app = make_app([StaticCheck("database"), StaticCheck("cache", fail=True)])
    with TestClient(app) as client:
        response = client.get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    failed = next(c for c in body["checks"] if c["name"] == "cache")
    assert failed == {**failed, "ok": False, "error": "ConnectionError"}


def test_health_endpoints_are_not_rate_limited(client: TestClient) -> None:
    for _ in range(20):  # capacity in tests is 5
        assert client.get("/healthz").status_code == 200
