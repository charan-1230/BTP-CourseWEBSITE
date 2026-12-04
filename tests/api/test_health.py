from fastapi.testclient import TestClient


def test_app_boots_and_openapi_loads():
    from app.main import app

    client = TestClient(app)
    assert client.get("/openapi.json").status_code == 200
