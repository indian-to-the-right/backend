from fastapi.testclient import TestClient

from main import app


def test_health_without_render(monkeypatch):
    monkeypatch.delenv("RENDER_GIT_COMMIT", raising=False)
    with TestClient(app) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "X-Commit-SHA" not in response.headers


def test_health_identifies_the_deployed_commit(monkeypatch):
    commit = "a" * 40
    monkeypatch.setenv("RENDER_GIT_COMMIT", commit)
    with TestClient(app) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Commit-SHA"] == commit
