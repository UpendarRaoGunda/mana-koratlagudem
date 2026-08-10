from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from pymongo import ReturnDocument

from .database import Database, get_database
from .kgm_chat import _ALLOWED_ROLES, _clean_nickname, _rate_limit, _require_chat_user


UTC = timezone.utc
router = APIRouter(prefix="/api/kgm-profile", tags=["KGM Profiles"])

MAX_AVATAR_BYTES = 5 * 1024 * 1024
DEFAULT_AVATAR_PRESET = "orbit-pop"
ALLOWED_AVATAR_PRESETS = {
    "orbit-pop",
    "cosmic-cat",
    "neon-alien",
    "astro-kid",
    "robo-rave",
    "dna-glow",
    "pixel-ghost",
    "brainwave",
    "frog-mode",
    "saturn-pop",
    "lightning-lab",
    "fire-maker",
    "star-bloom",
}


class ProfileUpdate(BaseModel):
    nickname: str | None = Field(default=None, min_length=2, max_length=24)
    role: str | None = Field(default=None, min_length=1, max_length=12)
    avatar_preset: str | None = Field(default=None, min_length=2, max_length=40)


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime | None) -> str:
    if not value:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _avatar_descriptor(user: dict[str, Any]) -> dict[str, Any]:
    user_id = str(user["_id"])
    kind = user.get("avatar_kind")
    file_id = user.get("avatar_file_id")
    if kind == "upload" and file_id:
        version = user.get("avatar_updated_at")
        version_value = int(version.timestamp()) if isinstance(version, datetime) else 1
        return {
            "type": "upload",
            "preset": None,
            "url": f"/api/kgm-profile/users/{user_id}/avatar?v={version_value}",
        }
    preset = user.get("avatar_preset") or DEFAULT_AVATAR_PRESET
    if preset not in ALLOWED_AVATAR_PRESETS:
        preset = DEFAULT_AVATAR_PRESET
    return {"type": "preset", "preset": preset, "url": None}


def _serialize_profile(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(user["_id"]),
        "email": user.get("email", ""),
        "nickname": user.get("nickname", "Village member"),
        "role": user.get("role", "Adult"),
        "avatar": _avatar_descriptor(user),
        "created_at": _iso(user.get("created_at")),
        "updated_at": _iso(user.get("updated_at")),
    }


def _sniff_avatar(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif", ".gif"
    raise HTTPException(status_code=400, detail="Avatar must be a JPG, PNG, WebP or GIF image")


def _delete_gridfs_file(db: Database, file_id: Any) -> None:
    if not file_id:
        return
    try:
        db.media.delete(file_id if isinstance(file_id, ObjectId) else ObjectId(str(file_id)))
    except Exception:
        # A missing old avatar must never prevent a user from choosing a new one.
        pass


@router.get("/presets")
def avatar_presets() -> dict[str, Any]:
    return {
        "default": DEFAULT_AVATAR_PRESET,
        "items": sorted(ALLOWED_AVATAR_PRESETS),
        "upload": {"max_bytes": MAX_AVATAR_BYTES, "types": ["image/jpeg", "image/png", "image/webp", "image/gif"]},
    }


@router.get("/me")
def get_profile(user: dict[str, Any] = Depends(_require_chat_user)) -> dict[str, Any]:
    return _serialize_profile(user)


@router.put("/me")
def update_profile(
    payload: ProfileUpdate,
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    remove_old_avatar = False

    if payload.nickname is not None:
        updates["nickname"] = _clean_nickname(payload.nickname)
    if payload.role is not None:
        if payload.role not in _ALLOWED_ROLES:
            raise HTTPException(status_code=400, detail="Choose Child, Teen or Adult")
        updates["role"] = payload.role
    if payload.avatar_preset is not None:
        preset = payload.avatar_preset.strip().lower()
        if preset not in ALLOWED_AVATAR_PRESETS:
            raise HTTPException(status_code=400, detail="Choose one of the KGM avatar presets")
        updates.update({
            "avatar_kind": "preset",
            "avatar_preset": preset,
            "avatar_file_id": None,
            "avatar_content_type": None,
            "avatar_updated_at": _now(),
        })
        remove_old_avatar = bool(user.get("avatar_file_id"))

    if not updates:
        return _serialize_profile(user)

    updates["updated_at"] = _now()
    updated = db.db.kgm_chat_users.find_one_and_update(
        {"_id": user["_id"]}, {"$set": updates}, return_document=ReturnDocument.AFTER
    )
    if remove_old_avatar:
        _delete_gridfs_file(db, user.get("avatar_file_id"))
    return _serialize_profile(updated or user)


@router.post("/me/avatar", status_code=status.HTTP_201_CREATED)
async def upload_avatar(
    request: Request,
    file: UploadFile = File(...),
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _rate_limit(request, f"avatar:{user['_id']}", 8, 60)
    data = await file.read(MAX_AVATAR_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="Choose an avatar image first")
    if len(data) > MAX_AVATAR_BYTES:
        raise HTTPException(status_code=413, detail="Avatar images must be 5 MB or smaller")

    content_type, extension = _sniff_avatar(data)
    grid_id = db.media.put(
        data,
        filename=f"kgm-avatar-{user['_id']}{extension}",
        content_type=content_type,
        metadata={"kind": "kgm-avatar", "user_id": str(user["_id"]), "uploaded_at": _now()},
    )
    previous_file = user.get("avatar_file_id")
    updated = db.db.kgm_chat_users.find_one_and_update(
        {"_id": user["_id"]},
        {"$set": {
            "avatar_kind": "upload",
            "avatar_preset": None,
            "avatar_file_id": grid_id,
            "avatar_content_type": content_type,
            "avatar_updated_at": _now(),
            "updated_at": _now(),
        }},
        return_document=ReturnDocument.AFTER,
    )
    if previous_file and previous_file != grid_id:
        _delete_gridfs_file(db, previous_file)
    return _serialize_profile(updated or user)


@router.delete("/me/avatar")
def reset_avatar(
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    previous_file = user.get("avatar_file_id")
    updated = db.db.kgm_chat_users.find_one_and_update(
        {"_id": user["_id"]},
        {"$set": {
            "avatar_kind": "preset",
            "avatar_preset": DEFAULT_AVATAR_PRESET,
            "avatar_file_id": None,
            "avatar_content_type": None,
            "avatar_updated_at": _now(),
            "updated_at": _now(),
        }},
        return_document=ReturnDocument.AFTER,
    )
    _delete_gridfs_file(db, previous_file)
    return _serialize_profile(updated or user)


@router.get("/users/{user_id}/avatar")
def get_uploaded_avatar(user_id: str, db: Database = Depends(get_database)) -> Response:
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=404, detail="Avatar not found")
    user = db.db.kgm_chat_users.find_one({"_id": ObjectId(user_id), "disabled": {"$ne": True}})
    if not user or user.get("avatar_kind") != "upload" or not user.get("avatar_file_id"):
        raise HTTPException(status_code=404, detail="Avatar not found")
    try:
        avatar = db.media.get(user["avatar_file_id"])
        content = avatar.read()
    except Exception as exc:
        raise HTTPException(status_code=404, detail="Avatar not found") from exc

    content_type = user.get("avatar_content_type") or getattr(avatar, "content_type", None) or "image/jpeg"
    filename = getattr(avatar, "filename", None) or f"kgm-avatar-{user_id}.jpg"
    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Cache-Control": "public, max-age=3600, stale-while-revalidate=86400",
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(filename)}",
            "X-Content-Type-Options": "nosniff",
        },
    )
