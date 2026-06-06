from fastapi.testclient import TestClient

from main import app


def test_summary_category_rejects_invalid_direction():
    client = TestClient(app)

    response = client.get("/summary/category", params={"direction": "all"})

    assert response.status_code == 400
    assert response.json() == {"detail": "direction must be 'expense' or 'income'"}
