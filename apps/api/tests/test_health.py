from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["content-type"] == "application/json"


def test_health_rejects_post(client: TestClient) -> None:
    assert client.post("/api/v1/health").status_code == 405


def test_openapi_and_swagger(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "CareLink API"
    operation = schema["paths"]["/api/v1/health"]["get"]
    assert "200" in operation["responses"]
    response = client.get("/docs")
    assert response.status_code == 200
    assert "SwaggerUIBundle" in response.text
    assert "/openapi.json" in response.text
