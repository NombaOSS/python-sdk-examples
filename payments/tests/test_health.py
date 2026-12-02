from fastapi.testclient import TestClient

from payments_example.app import app


def test_health() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_virtual_account_rejects_bad_body() -> None:
    client = TestClient(app)
    response = client.post("/v1/virtual-accounts", json={"accountRef": "too-short"})
    assert response.status_code == 400
    assert response.json()["error"] == "Bad Request"
