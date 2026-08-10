from __future__ import annotations

import os

os.environ["MONGO_MOCK"] = "1"
os.environ["MONGODB_DB"] = "mana_koratlagudem_chat_test"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-api-tests"

from fastapi.testclient import TestClient

from backend.app.database import reset_database_for_tests
from backend.app.main import create_app


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register(client: TestClient, email: str, nickname: str, role: str = "Teen", password: str = "1234") -> dict:
    response = client.post(
        "/api/kgm-chat/auth/register",
        json={"email": email, "password": password, "nickname": nickname, "role": role},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_kgm_account_auth_and_village_chat_flow() -> None:
    reset_database_for_tests()
    with TestClient(create_app()) as client:
        health = client.get("/api/kgm-chat/health")
        assert health.status_code == 200
        assert health.json()["database"] == "connected"
        assert health.json()["accounts"] == "email-password"
        assert health.json()["email_verification"] == "disabled"

        unauthenticated = client.get("/api/kgm-chat/messages")
        assert unauthenticated.status_code == 401

        sender = register(client, "kid@example.com", "CuriousKiran", "Teen")
        assert sender["verification_required"] is False
        assert sender["user"]["email_verified"] is False
        sender_token = sender["token"]

        me = client.get("/api/kgm-chat/auth/me", headers=auth(sender_token))
        assert me.status_code == 200
        assert me.json()["nickname"] == "CuriousKiran"
        assert me.json()["email"] == "kid@example.com"

        duplicate = client.post(
            "/api/kgm-chat/auth/register",
            json={"email": "kid@example.com", "password": "4321", "nickname": "AnotherName", "role": "Child"},
        )
        assert duplicate.status_code == 409

        wrong_password = client.post("/api/kgm-chat/auth/login", json={"email": "kid@example.com", "password": "9999"})
        assert wrong_password.status_code == 401

        login = client.post("/api/kgm-chat/auth/login", json={"email": "kid@example.com", "password": "1234"})
        assert login.status_code == 200
        assert login.json()["user"]["nickname"] == "CuriousKiran"

        updated = client.put(
            "/api/kgm-chat/auth/me",
            headers=auth(sender_token),
            json={"nickname": "KiranScience", "role": "Teen"},
        )
        assert updated.status_code == 200
        assert updated.json()["nickname"] == "KiranScience"

        created = client.post(
            "/api/kgm-chat/messages",
            headers=auth(sender_token),
            json={"text": "Hello Koratlagudem!"},
        )
        assert created.status_code == 201, created.text
        message = created.json()
        assert message["mine"] is True
        assert message["nickname"] == "KiranScience"

        listed = client.get("/api/kgm-chat/messages", headers=auth(sender_token))
        assert listed.status_code == 200
        assert listed.json()["items"][-1]["text"] == "Hello Koratlagudem!"
        assert listed.json()["items"][-1]["mine"] is True

        blocked = client.post(
            "/api/kgm-chat/messages",
            headers=auth(sender_token),
            json={"text": "Call me on 9876543210"},
        )
        assert blocked.status_code == 400

        reporter = register(client, "adult@example.com", "VillageAunty", "Adult")
        reporter_headers = auth(reporter["token"])
        reported = client.post(
            f"/api/kgm-chat/messages/{message['id']}/report",
            headers=reporter_headers,
            json={"reason": "Uncomfortable"},
        )
        assert reported.status_code == 201
        duplicate_report = client.post(
            f"/api/kgm-chat/messages/{message['id']}/report",
            headers=reporter_headers,
            json={"reason": "Again"},
        )
        assert duplicate_report.status_code == 201
        assert duplicate_report.json().get("already_reported") is True

        deleted = client.post(f"/api/kgm-chat/messages/{message['id']}/delete", headers=auth(sender_token))
        assert deleted.status_code == 200
        after_delete = client.get("/api/kgm-chat/messages", headers=auth(sender_token))
        assert all(item["id"] != message["id"] for item in after_delete.json()["items"])
    reset_database_for_tests()
