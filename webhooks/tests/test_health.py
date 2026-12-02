from fastapi.testclient import TestClient

from webhooks_example.app import app


def test_health() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_banks_list_rejects_bad_body() -> None:
    client = TestClient(app)
    response = client.post(
        "/v1/transfers/lookup-bank-account", json={"accountNumber": "123"}
    )
    assert response.status_code == 400
    assert response.json()["error"] == "Bad Request"
