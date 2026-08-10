from __future__ import annotations

import os

os.environ["MONGO_MOCK"] = "1"
os.environ["MONGODB_DB"] = "mana_koratlagudem_profile_test"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-api-tests"

from fastapi.testclient import TestClient

from backend.app.database import reset_database_for_tests
from backend.app.main import create_app


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register(client: TestClient) -> dict:
    response = client.post(
        "/api/kgm-chat/auth/register",
        json={"email": "avatar@example.com", "password": "1234", "nickname": "NeonNani", "role": "Teen"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_profile_presets_upload_and_reset() -> None:
    reset_database_for_tests()
    with TestClient(create_app()) as client:
        account = register(client)
        headers = auth(account["token"])

        presets = client.get("/api/kgm-profile/presets")
        assert presets.status_code == 200
        assert "cosmic-cat" in presets.json()["items"]

        profile = client.get("/api/kgm-profile/me", headers=headers)
        assert profile.status_code == 200
        assert profile.json()["avatar"]["type"] == "preset"

        updated = client.put(
            "/api/kgm-profile/me",
            headers=headers,
            json={"nickname": "OrbitNani", "role": "Teen", "avatar_preset": "neon-alien"},
        )
        assert updated.status_code == 200
        assert updated.json()["nickname"] == "OrbitNani"
        assert updated.json()["avatar"]["preset"] == "neon-alien"

        bad = client.put("/api/kgm-profile/me", headers=headers, json={"avatar_preset": "not-real"})
        assert bad.status_code == 400

        # Minimal valid PNG signature plus harmless bytes; the service validates the
        # file signature and stores the original bytes without decoding the image.
        png = b"\x89PNG\r\n\x1a\n" + b"avatar-test-data"
        uploaded = client.post(
            "/api/kgm-profile/me/avatar",
            headers=headers,
            files={"file": ("avatar.png", png, "image/png")},
        )
        assert uploaded.status_code == 201, uploaded.text
        body = uploaded.json()
        assert body["avatar"]["type"] == "upload"
        assert body["avatar"]["url"].startswith("/api/kgm-profile/users/")

        public_avatar = client.get(body["avatar"]["url"])
        assert public_avatar.status_code == 200
        assert public_avatar.headers["content-type"].startswith("image/png")
        assert public_avatar.content == png

        reset = client.delete("/api/kgm-profile/me/avatar", headers=headers)
        assert reset.status_code == 200
        assert reset.json()["avatar"]["type"] == "preset"
        assert reset.json()["avatar"]["preset"] == "orbit-pop"

    reset_database_for_tests()
