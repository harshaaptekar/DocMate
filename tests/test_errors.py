from fastapi.testclient import TestClient


def test_app_error_uses_standard_format(client: TestClient) -> None:
    response = client.get("/missing")
    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "not_found",
            "message": "File not found",
            "request_id": response.headers["X-Request-ID"],
        }
    }


def test_unknown_route_uses_standard_format(client: TestClient) -> None:
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_validation_error_lists_fields_without_input(client: TestClient) -> None:
    response = client.get("/items/not-a-number")
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"]["fields"][0]["loc"] == ["path", "item_id"]
    assert "not-a-number" not in response.text


def test_unexpected_error_returns_500_without_leaking_details(client: TestClient) -> None:
    response = client.get("/boom")
    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "internal_error"
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert "secret internal detail" not in response.text
    assert response.headers["X-Content-Type-Options"] == "nosniff"
