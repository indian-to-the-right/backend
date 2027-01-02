from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi.testclient import TestClient

from main import app


def test_refresh_rotates_once_and_logout_is_per_device():
    unique = uuid4().hex
    login = {"email": f"{unique}@example.com", "password": "example-test-password"}
    with TestClient(app) as client:
        registration = client.post(
            "/v1/auth/register",
            json={**login, "handle": unique[:24], "display_name": "テスト"},
        )
        assert registration.status_code == 201, registration.json()
        assert registration.headers["Cache-Control"] == "private, no-store"
        first = registration.json()
        assert "password" not in first["account"]

        duplicate = client.post(
            "/v1/auth/register",
            json={
                **login,
                "email": login["email"].upper(),
                "handle": unique[4:],
                "display_name": "テスト",
            },
        )
        assert duplicate.status_code == 409
        second_response = client.post("/v1/auth/login", json=login)
        assert second_response.status_code == 200
        second = second_response.json()

    def refresh():
        with TestClient(app) as client:
            return client.post(
                "/v1/auth/refresh", json={"refresh_token": first["refresh_token"]}
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: refresh(), range(2)))
    assert sorted(response.status_code for response in responses) == [200, 401]
    rotated = next(response.json() for response in responses if response.is_success)

    with TestClient(app) as client:

        def account(token):
            return client.get("/v1/me", headers={"Authorization": f"Bearer {token}"})

        old = account(first["access_token"])
        assert old.status_code == 401
        assert old.headers["WWW-Authenticate"] == "Bearer"
        assert account(rotated["access_token"]).status_code == 200

        for _ in range(2):
            response = client.post(
                "/v1/auth/logout", json={"refresh_token": rotated["refresh_token"]}
            )
            assert response.status_code == 204
        assert account(rotated["access_token"]).status_code == 401
        assert account(second["access_token"]).status_code == 200


def test_validation_never_echoes_password():
    password = "secret"
    with TestClient(app) as client:
        response = client.post(
            "/v1/auth/login", json={"email": "user@example.com", "password": password}
        )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert password not in response.text
