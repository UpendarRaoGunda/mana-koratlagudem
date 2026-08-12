from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import secrets
import threading
import time
import urllib.error
import urllib.request
from typing import Any

from .database import get_database

_started = False
_lock = threading.Lock()


def _json_request(url: str, payload: dict[str, Any], token: str | None = None) -> tuple[int, dict[str, Any]]:
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            return response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        try:
            data = json.loads(exc.read().decode("utf-8") or "{}")
        except Exception:
            data = {"detail": str(exc)}
        return exc.code, data


def _multipart(fields: dict[str, str], filename: str, content_type: str, content: bytes) -> tuple[bytes, str]:
    boundary = f"----kgm-migrate-{secrets.token_hex(12)}"
    parts: list[bytes] = []
    for key, value in fields.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode())
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename.replace(chr(34), '')}\"\r\nContent-Type: {content_type}\r\n\r\n".encode()
    )
    parts.append(content)
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    return b"".join(parts), boundary


def _upload(target: str, token: str, item: dict[str, Any], content: bytes) -> tuple[int, dict[str, Any]]:
    filename = str(item.get("filename") or "upload")[:180]
    content_type = str(item.get("content_type") or mimetypes.guess_type(filename)[0] or "application/octet-stream")
    body, boundary = _multipart(
        {
            "title": str(item.get("title") or filename)[:100],
            "description": str(item.get("description") or "")[:500],
            "rights_confirmed": "true",
        },
        filename,
        content_type,
        content,
    )
    request = urllib.request.Request(
        f"{target}/api/kgm-uploads",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(body)),
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        try:
            data = json.loads(exc.read().decode("utf-8") or "{}")
        except Exception:
            data = {"detail": str(exc)}
        return exc.code, data


def _account(target: str, user_id: str, nickname: str, role: str, secret: str) -> str:
    email = f"legacy-{user_id}@migration.kgm"
    password = hashlib.sha256(f"{secret}:{user_id}".encode()).hexdigest()[:32]
    payload = {"email": email, "password": password, "nickname": nickname[:24] or "KGM member", "role": role if role in {"Child", "Teen", "Adult"} else "Adult"}
    status, data = _json_request(f"{target}/api/kgm-chat/auth/register", payload)
    if status == 201 and data.get("token"):
        return str(data["token"])
    status, data = _json_request(f"{target}/api/kgm-chat/auth/login", {"email": email, "password": password})
    if status == 200 and data.get("token"):
        return str(data["token"])
    raise RuntimeError(f"could not create migration account ({status}: {data.get('detail')})")


def _run() -> None:
    target = os.getenv("KGM_EXPORT_TARGET", "").rstrip("/")
    secret = os.getenv("KGM_EXPORT_SECRET", "")
    if not target or not secret:
        return
    time.sleep(4)
    db = get_database()
    marker = db.db.kgm_export_migrations
    uploads = list(db.db.kgm_public_uploads.find({"hidden": {"$ne": True}}).sort("created_at", 1))
    print(f"[kgm-export] starting one-time push of {len(uploads)} uploads")
    exported = 0
    failed = 0
    tokens: dict[str, str] = {}
    for item in uploads:
        source_id = str(item["_id"])
        if marker.find_one({"target": target, "source_id": source_id, "status": "done"}):
            continue
        try:
            uploader_id = str(item.get("uploader_id") or "legacy")
            user = db.db.kgm_chat_users.find_one({"_id": item.get("uploader_id")}) if item.get("uploader_id") else None
            nickname = str((user or {}).get("nickname") or "KGM member")
            role = str((user or {}).get("role") or "Adult")
            if uploader_id not in tokens:
                tokens[uploader_id] = _account(target, uploader_id, nickname, role, secret)
            media_id = item.get("media_id")
            if not media_id or not db.media.exists(media_id):
                raise RuntimeError("source media is missing")
            grid_out = db.media.get(media_id)
            content = grid_out.read()
            status, result = _upload(target, tokens[uploader_id], item, content)
            if status not in {200, 201}:
                raise RuntimeError(f"target upload failed ({status}: {result.get('detail')})")
            marker.update_one(
                {"target": target, "source_id": source_id},
                {"$set": {"status": "done", "target_id": result.get("id"), "completed_at": time.time()}},
                upsert=True,
            )
            exported += 1
            print(f"[kgm-export] exported {source_id} -> {result.get('id')}")
        except Exception as exc:
            failed += 1
            marker.update_one(
                {"target": target, "source_id": source_id},
                {"$set": {"status": "failed", "error": str(exc)[:500], "updated_at": time.time()}},
                upsert=True,
            )
            print(f"[kgm-export] failed {source_id}: {exc}")
    print(f"[kgm-export] complete: {exported} exported, {failed} failed")


def maybe_start_export() -> None:
    global _started
    if not os.getenv("KGM_EXPORT_TARGET") or not os.getenv("KGM_EXPORT_SECRET"):
        return
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_run, name="kgm-export-once", daemon=True).start()
