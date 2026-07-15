from __future__ import annotations

import os

os.environ["MONGO_MOCK"] = "1"
os.environ["MONGODB_DB"] = "mana_koratlagudem_test"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-api-tests"

import pytest
from fastapi.testclient import TestClient

from backend.app.database import reset_database_for_tests
from backend.app.main import create_app


@pytest.fixture()
def client() -> TestClient:
    reset_database_for_tests()
    with TestClient(create_app()) as test_client:
        yield test_client
    reset_database_for_tests()


def register(client: TestClient, email: str, handle: str, name: str) -> dict:
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "StrongPass123!", "display_name": name, "handle": handle},
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_android_apk_download(client: TestClient) -> None:
    response = client.get("/downloads/ManaKoratlagudem.apk")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/vnd.android.package-archive"
    assert "ManaKoratlagudem.apk" in response.headers["content-disposition"]
    assert len(response.content) > 10_000_000


def test_health_register_login_and_persistent_profile_update(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database"] == "connected"

    account = register(client, "anusha@example.com", "anusha_k", "Anusha Reddy")
    token = account["token"]

    updated = client.put(
        "/api/users/me",
        headers=auth(token),
        json={"display_name": "Anusha Gunda", "bio": "Sharing our village progress", "location": "Temple Road"},
    )
    assert updated.status_code == 200
    assert updated.json()["display_name"] == "Anusha Gunda"
    assert updated.json()["bio"] == "Sharing our village progress"

    persisted = client.get("/api/users/me", headers=auth(token))
    assert persisted.json()["location"] == "Temple Road"

    login = client.post("/api/auth/login", json={"email": "anusha@example.com", "password": "StrongPass123!"})
    assert login.status_code == 200
    assert login.json()["user"]["display_name"] == "Anusha Gunda"


def test_live_social_flow_posts_interactions_follow_messages_and_notifications(client: TestClient) -> None:
    anusha = register(client, "anusha@example.com", "anusha_k", "Anusha")
    ravi = register(client, "ravi@example.com", "ravi_farms", "Ravi")
    anusha_headers = auth(anusha["token"])
    ravi_headers = auth(ravi["token"])

    created = client.post(
        "/api/posts",
        headers=anusha_headers,
        data={"caption": "Water supply starts at 7 AM", "kind": "ALERT", "location": "Koratlagudem", "visibility": "VILLAGE"},
    )
    assert created.status_code == 201, created.text
    post_id = created.json()["id"]

    feed = client.get("/api/feed", headers=ravi_headers)
    assert feed.status_code == 200
    assert feed.json()["items"][0]["caption"] == "Water supply starts at 7 AM"

    like = client.post(f"/api/posts/{post_id}/like", headers=ravi_headers)
    save = client.post(f"/api/posts/{post_id}/save", headers=ravi_headers)
    comment = client.post(f"/api/posts/{post_id}/comments", headers=ravi_headers, json={"text": "Thank you for the update"})
    assert like.json() == {"liked": True, "likes_count": 1}
    assert save.json()["saved"] is True
    assert comment.status_code == 201

    follow = client.post(f"/api/users/{anusha['user']['id']}/follow", headers=ravi_headers)
    assert follow.json()["following"] is True

    assert client.get("/api/saved", headers=ravi_headers).json()["items"][0]["id"] == post_id
    assert client.get(f"/api/users/{anusha['user']['id']}/posts", headers=ravi_headers).json()["items"][0]["id"] == post_id

    message = client.post(
        f"/api/conversations/{anusha['user']['id']}/messages",
        headers=ravi_headers,
        json={"text": "Can you confirm the west-street timing?"},
    )
    assert message.status_code == 201

    conversations = client.get("/api/conversations", headers=anusha_headers)
    assert conversations.json()["items"][0]["unread_count"] == 1
    messages = client.get(f"/api/conversations/{ravi['user']['id']}/messages", headers=anusha_headers)
    assert messages.json()["items"][0]["text"] == "Can you confirm the west-street timing?"

    notifications = client.get("/api/notifications", headers=anusha_headers)
    assert notifications.status_code == 200
    assert notifications.json()["unread_count"] >= 3


def test_story_explore_validation_and_duplicate_account(client: TestClient) -> None:
    account = register(client, "member@example.com", "village_member", "Village Member")
    headers = auth(account["token"])
    story = client.post(
        "/api/posts",
        headers=headers,
        data={"caption": "Sunrise near the fields", "kind": "STORY", "location": "East fields"},
    )
    assert story.status_code == 201
    stories = client.get("/api/stories", headers=headers)
    assert len(stories.json()["items"]) == 1
    assert client.get("/api/feed", headers=headers).json()["items"] == []

    duplicate = client.post(
        "/api/auth/register",
        json={"email": "member@example.com", "password": "StrongPass123!", "display_name": "Another", "handle": "another_handle"},
    )
    assert duplicate.status_code == 409

    invalid_kind = client.post("/api/posts", headers=headers, data={"caption": "Bad", "kind": "UNKNOWN"})
    assert invalid_kind.status_code == 400
