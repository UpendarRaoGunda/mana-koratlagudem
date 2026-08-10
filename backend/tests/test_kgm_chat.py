from __future__ import annotations

import os

os.environ["MONGO_MOCK"] = "1"
os.environ["MONGODB_DB"] = "mana_koratlagudem_chat_test"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-api-tests"

from fastapi.testclient import TestClient

from backend.app.database import reset_database_for_tests
from backend.app.main import create_app


def profile(client_id: str, nickname: str = "VillageLearner", role: str = "Teen") -> dict[str, str]:
    return {"client_id": client_id, "nickname": nickname, "role": role}


def test_public_chat_send_list_report_and_delete() -> None:
    reset_database_for_tests()
    with TestClient(create_app()) as client:
        health = client.get("/api/kgm-chat/health")
        assert health.status_code == 200
        assert health.json()["database"] == "connected"

        sender = "client-sender-123456789"
        created = client.post("/api/kgm-chat/messages", json={**profile(sender), "text": "Hello Koratlagudem!"})
        assert created.status_code == 201, created.text
        message = created.json()
        assert message["mine"] is True

        listed = client.get(f"/api/kgm-chat/messages?client_id={sender}")
        assert listed.status_code == 200
        assert listed.json()["items"][-1]["text"] == "Hello Koratlagudem!"
        assert listed.json()["items"][-1]["mine"] is True

        blocked = client.post("/api/kgm-chat/messages", json={**profile(sender), "text": "Call me on 9876543210"})
        assert blocked.status_code == 400

        reporter = "client-reporter-1234567"
        reported = client.post(f"/api/kgm-chat/messages/{message['id']}/report", json={"client_id": reporter, "reason": "Uncomfortable"})
        assert reported.status_code == 201
        duplicate = client.post(f"/api/kgm-chat/messages/{message['id']}/report", json={"client_id": reporter, "reason": "Again"})
        assert duplicate.status_code == 201
        assert duplicate.json().get("already_reported") is True

        deleted = client.post(f"/api/kgm-chat/messages/{message['id']}/delete", json={"client_id": sender})
        assert deleted.status_code == 200
        after_delete = client.get(f"/api/kgm-chat/messages?client_id={sender}")
        assert all(item["id"] != message["id"] for item in after_delete.json()["items"])
    reset_database_for_tests()
