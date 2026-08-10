from __future__ import annotations

import io
import os
import zipfile

os.environ["MONGO_MOCK"] = "1"
os.environ["MONGODB_DB"] = "mana_koratlagudem_upload_test"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-upload-tests"

from fastapi.testclient import TestClient

from backend.app.database import reset_database_for_tests
from backend.app.main import create_app


def register(client: TestClient, email: str, nickname: str) -> tuple[str, dict]:
    response = client.post(
        "/api/kgm-chat/auth/register",
        json={"email": email, "password": "1234", "nickname": nickname, "role": "Adult"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["token"], body["user"]


def tiny_png() -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"KGM-test-image"


def tiny_apk() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("AndroidManifest.xml", b"manifest")
        archive.writestr("classes.dex", b"dex\n035\x00kgm")
    return buffer.getvalue()


def test_public_gallery_upload_stream_report_and_delete() -> None:
    reset_database_for_tests()
    with TestClient(create_app()) as client:
        owner_token, owner = register(client, "owner@example.com", "VillageMaker")
        viewer_token, _ = register(client, "viewer@example.com", "VillageViewer")
        owner_headers = {"Authorization": f"Bearer {owner_token}"}
        viewer_headers = {"Authorization": f"Bearer {viewer_token}"}

        image_bytes = tiny_png()
        created = client.post(
            "/api/kgm-uploads",
            headers=owner_headers,
            data={"title": "Village sunrise", "description": "Morning near our fields", "rights_confirmed": "true"},
            files={"file": ("sunrise.png", image_bytes, "image/png")},
        )
        assert created.status_code == 201, created.text
        item = created.json()
        assert item["kind"] == "image"
        assert item["uploader"]["id"] == owner["id"]
        assert len(item["sha256"]) == 64

        public_list = client.get("/api/kgm-uploads")
        assert public_list.status_code == 200
        assert public_list.json()["items"][0]["title"] == "Village sunrise"

        full_file = client.get(item["file_url"])
        assert full_file.status_code == 200
        assert full_file.content == image_bytes
        assert full_file.headers["content-type"].startswith("image/png")

        ranged = client.get(item["file_url"], headers={"Range": "bytes=0-3"})
        assert ranged.status_code == 206
        assert ranged.content == image_bytes[:4]
        assert ranged.headers["content-range"].startswith("bytes 0-3/")

        first_report = client.post(
            f"/api/kgm-uploads/{item['id']}/report",
            headers=viewer_headers,
            json={"reason": "Please review this upload"},
        )
        assert first_report.status_code == 201
        duplicate_report = client.post(
            f"/api/kgm-uploads/{item['id']}/report",
            headers=viewer_headers,
            json={"reason": "Please review this upload"},
        )
        assert duplicate_report.status_code == 201
        assert duplicate_report.json().get("already_reported") is True

        mine = client.get("/api/kgm-uploads/mine", headers=owner_headers)
        assert mine.status_code == 200
        assert mine.json()["items"][0]["id"] == item["id"]

        updated = client.put(
            f"/api/kgm-uploads/{item['id']}",
            headers=owner_headers,
            json={"title": "Village sunrise updated", "description": "Shared by our village maker"},
        )
        assert updated.status_code == 200
        assert updated.json()["title"] == "Village sunrise updated"

        deleted = client.delete(f"/api/kgm-uploads/{item['id']}", headers=owner_headers)
        assert deleted.status_code == 200
        assert client.get(item["file_url"]).status_code == 404
    reset_database_for_tests()


def test_apk_is_public_but_marked_unverified() -> None:
    reset_database_for_tests()
    with TestClient(create_app()) as client:
        token, _ = register(client, "apk@example.com", "YoungCoder")
        created = client.post(
            "/api/kgm-uploads",
            headers={"Authorization": f"Bearer {token}"},
            data={"title": "My first app", "description": "A small community Android app", "rights_confirmed": "true"},
            files={"file": ("my-first-app.apk", tiny_apk(), "application/vnd.android.package-archive")},
        )
        assert created.status_code == 201, created.text
        item = created.json()
        assert item["kind"] == "apk"
        assert item["community_warning"] == "Unverified community APK"
        downloaded = client.get(item["download_url"])
        assert downloaded.status_code == 200
        assert "attachment" in downloaded.headers.get("content-disposition", "")
    reset_database_for_tests()
