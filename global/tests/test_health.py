from fastapi.testclient import TestClient

from global_example.app import app


def test_health() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_initiate_inflow_rejects_bad_body() -> None:
    client = TestClient(app)
    response = client.post(
        "/v1/global-collections/inflows", json={"phoneNumber": "0801"}
    )
    assert response.status_code == 400
    assert response.json()["error"] == "Bad Request"
