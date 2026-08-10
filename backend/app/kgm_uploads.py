from __future__ import annotations

import hashlib
import io
import re
import zipfile
from datetime import datetime, timezone
from pathlib import PurePath
from typing import Any, Iterator

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from .database import Database, get_database
from .kgm_chat import _require_chat_user


UTC = timezone.utc
router = APIRouter(prefix="/api/kgm-uploads", tags=["KGM Public Gallery"])
_indexed_databases: set[int] = set()

MAX_BYTES = {
    "image": 10 * 1024 * 1024,
    "audio": 25 * 1024 * 1024,
    "video": 50 * 1024 * 1024,
    "apk": 50 * 1024 * 1024,
}

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
AUDIO_TYPES = {"audio/mpeg", "audio/mp4", "audio/x-m4a", "audio/wav", "audio/x-wav", "audio/ogg", "audio/webm"}
VIDEO_TYPES = {"video/mp4", "video/webm"}
APK_TYPES = {"application/vnd.android.package-archive", "application/octet-stream"}
_ALLOWED_KINDS = {"image", "audio", "video", "apk"}

_LINK_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[^\s@]+@[^\s@]+\.[^\s@]+\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[\s\-()]*){8,}(?!\d)")
_SPACE_RE = re.compile(r"\s+")
_BLOCKED_TERMS = {
    "porn", "nude", "nudes", "sext", "sexual content", "rape", "kill yourself",
    "suicide pact", "meet me alone", "send photo", "send pics", "send number",
}


class UploadUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)


class UploadReport(BaseModel):
    reason: str = Field(default="Unsafe or inappropriate upload", min_length=2, max_length=160)


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime | None) -> str:
    if not value:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _oid(value: str) -> ObjectId:
    if not ObjectId.is_valid(value):
        raise HTTPException(status_code=404, detail="Upload not found")
    return ObjectId(value)


def _clean_public_text(value: str, *, label: str, limit: int, allow_empty: bool = False) -> str:
    cleaned = _SPACE_RE.sub(" ", value.strip())
    if not cleaned and allow_empty:
        return ""
    if not cleaned:
        raise HTTPException(status_code=400, detail=f"Add a {label}")
    if _LINK_RE.search(cleaned) or _EMAIL_RE.search(cleaned) or _PHONE_RE.search(cleaned):
        raise HTTPException(status_code=400, detail=f"Please do not put links or personal contact details in the {label}")
    lowered = cleaned.casefold()
    if any(term in lowered for term in _BLOCKED_TERMS):
        raise HTTPException(status_code=400, detail=f"That {label} is not suitable for the public village gallery")
    return cleaned[:limit]


def _classify_upload(filename: str, content_type: str | None) -> tuple[str, str]:
    name = filename.lower().strip()
    suffix = PurePath(name).suffix.lower()
    mime = (content_type or "application/octet-stream").lower().strip()
    if suffix == ".apk" and mime in APK_TYPES:
        return "apk", "application/vnd.android.package-archive"
    if mime in IMAGE_TYPES:
        return "image", mime
    if mime in AUDIO_TYPES:
        return "audio", mime
    if mime in VIDEO_TYPES:
        return "video", mime
    raise HTTPException(status_code=415, detail="Use JPG, PNG, WebP, GIF, MP3, M4A, WAV, OGG, WebM, MP4 or APK files")


def _validate_file_signature(kind: str, mime: str, filename: str, content: bytes) -> None:
    valid = False
    if kind == "apk":
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                names = set(archive.namelist())
                valid = "AndroidManifest.xml" in names
        except (zipfile.BadZipFile, OSError):
            valid = False
    elif mime == "image/jpeg":
        valid = content.startswith(b"\xff\xd8\xff")
    elif mime == "image/png":
        valid = content.startswith(b"\x89PNG\r\n\x1a\n")
    elif mime == "image/gif":
        valid = content.startswith((b"GIF87a", b"GIF89a"))
    elif mime == "image/webp":
        valid = len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    elif mime in {"audio/wav", "audio/x-wav"}:
        valid = len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WAVE"
    elif mime == "audio/ogg":
        valid = content.startswith(b"OggS")
    elif mime == "audio/mpeg":
        valid = content.startswith(b"ID3") or (len(content) >= 2 and content[0] == 0xFF and (content[1] & 0xE0) == 0xE0)
    elif mime in {"audio/mp4", "audio/x-m4a", "video/mp4"}:
        valid = len(content) >= 12 and b"ftyp" in content[4:16]
    elif mime in {"audio/webm", "video/webm"}:
        valid = content.startswith(b"\x1a\x45\xdf\xa3")
    if not valid:
        label = "Android APK" if kind == "apk" else kind
        raise HTTPException(status_code=415, detail=f"The selected file does not appear to be a valid {label} file")


def _ensure_indexes(db: Database) -> None:
    key = id(db.db)
    if key in _indexed_databases:
        return
    db.db.kgm_public_uploads.create_index([("hidden", 1), ("created_at", -1)])
    db.db.kgm_public_uploads.create_index([("kind", 1), ("hidden", 1), ("created_at", -1)])
    db.db.kgm_public_uploads.create_index([("uploader_id", 1), ("created_at", -1)])
    db.db.kgm_upload_reports.create_index([("upload_id", 1), ("reporter_id", 1)], unique=True)
    _indexed_databases.add(key)


def _uploader(db: Database, uploader_id: ObjectId) -> dict[str, Any]:
    user = db.db.kgm_chat_users.find_one({"_id": uploader_id})
    if not user:
        return {"id": str(uploader_id), "nickname": "Village member", "role": "Adult"}
    return {
        "id": str(user["_id"]),
        "nickname": user.get("nickname", "Village member"),
        "role": user.get("role", "Adult"),
    }


def _serialize(db: Database, item: dict[str, Any]) -> dict[str, Any]:
    upload_id = str(item["_id"])
    kind = item.get("kind", "image")
    return {
        "id": upload_id,
        "title": item.get("title", "Untitled upload"),
        "description": item.get("description", ""),
        "kind": kind,
        "content_type": item.get("content_type", "application/octet-stream"),
        "filename": item.get("filename", "upload"),
        "size": int(item.get("size", 0)),
        "sha256": item.get("sha256", ""),
        "created_at": _iso(item.get("created_at")),
        "uploader": _uploader(db, item["uploader_id"]),
        "file_url": f"/api/kgm-uploads/{upload_id}/file",
        "download_url": f"/api/kgm-uploads/{upload_id}/file?download=1",
        "report_count": int(item.get("report_count", 0)),
        "community_warning": "Unverified community APK" if kind == "apk" else None,
    }


def _grid_chunks(grid_out: Any, start: int, end: int, chunk_size: int = 1024 * 512) -> Iterator[bytes]:
    grid_out.seek(start)
    remaining = end - start + 1
    while remaining > 0:
        chunk = grid_out.read(min(chunk_size, remaining))
        if not chunk:
            break
        remaining -= len(chunk)
        yield chunk


@router.get("")
def list_public_uploads(
    kind: str = Query(default="all", max_length=10),
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=60, ge=1, le=120),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    normalized_kind = kind.lower().strip()
    if normalized_kind != "all" and normalized_kind not in _ALLOWED_KINDS:
        raise HTTPException(status_code=400, detail="Unknown gallery type")
    query: dict[str, Any] = {"hidden": {"$ne": True}}
    if normalized_kind != "all":
        query["kind"] = normalized_kind
    if q.strip():
        pattern = {"$regex": re.escape(q.strip()), "$options": "i"}
        query["$or"] = [{"title": pattern}, {"description": pattern}, {"filename": pattern}]
    items = list(db.db.kgm_public_uploads.find(query).sort("created_at", -1).limit(limit))
    return {"items": [_serialize(db, item) for item in items], "public": True}


@router.get("/mine")
def list_my_uploads(
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    items = list(db.db.kgm_public_uploads.find({"uploader_id": user["_id"], "hidden": {"$ne": True}}).sort("created_at", -1).limit(120))
    return {"items": [_serialize(db, item) for item in items]}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_public_upload(
    title: str = Form(..., min_length=1, max_length=100),
    description: str = Form(default="", max_length=500),
    rights_confirmed: bool = Form(...),
    file: UploadFile = File(...),
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    if not rights_confirmed:
        raise HTTPException(status_code=400, detail="Confirm that you own this file or have permission to share it")
    if not file.filename:
        raise HTTPException(status_code=400, detail="Choose a file to upload")
    kind, normalized_type = _classify_upload(file.filename, file.content_type)
    cap = MAX_BYTES[kind]
    content = await file.read(cap + 1)
    if len(content) > cap:
        raise HTTPException(status_code=413, detail=f"{kind.title()} uploads must be {cap // (1024 * 1024)} MB or smaller")
    if not content:
        raise HTTPException(status_code=400, detail="That file is empty")
    _validate_file_signature(kind, normalized_type, file.filename, content)
    digest = hashlib.sha256(content).hexdigest()
    safe_title = _clean_public_text(title, label="title", limit=100)
    safe_description = _clean_public_text(description, label="description", limit=500, allow_empty=True)
    media_id = db.media.put(
        content,
        filename=file.filename,
        content_type=normalized_type,
        metadata={"kgm_public": True, "kind": kind, "uploader_id": str(user["_id"]), "sha256": digest},
    )
    document = {
        "uploader_id": user["_id"],
        "title": safe_title,
        "description": safe_description,
        "kind": kind,
        "content_type": normalized_type,
        "filename": file.filename[:180],
        "size": len(content),
        "sha256": digest,
        "media_id": media_id,
        "report_count": 0,
        "hidden": False,
        "created_at": _now(),
        "updated_at": _now(),
    }
    try:
        result = db.db.kgm_public_uploads.insert_one(document)
    except Exception:
        if db.media.exists(media_id):
            db.media.delete(media_id)
        raise
    document["_id"] = result.inserted_id
    return _serialize(db, document)


@router.put("/{upload_id}")
def update_public_upload(
    upload_id: str,
    payload: UploadUpdate,
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    if payload.title is not None:
        updates["title"] = _clean_public_text(payload.title, label="title", limit=100)
    if payload.description is not None:
        updates["description"] = _clean_public_text(payload.description, label="description", limit=500, allow_empty=True)
    updates["updated_at"] = _now()
    updated = db.db.kgm_public_uploads.find_one_and_update(
        {"_id": _oid(upload_id), "uploader_id": user["_id"], "hidden": {"$ne": True}},
        {"$set": updates},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Upload not found or not owned by you")
    return _serialize(db, updated)


@router.delete("/{upload_id}")
def delete_public_upload(
    upload_id: str,
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, bool]:
    item = db.db.kgm_public_uploads.find_one({"_id": _oid(upload_id), "uploader_id": user["_id"]})
    if not item:
        raise HTTPException(status_code=404, detail="Upload not found or not owned by you")
    media_id = item.get("media_id")
    if media_id and db.media.exists(media_id):
        db.media.delete(media_id)
    db.db.kgm_upload_reports.delete_many({"upload_id": item["_id"]})
    db.db.kgm_public_uploads.delete_one({"_id": item["_id"]})
    return {"ok": True}


@router.post("/{upload_id}/report", status_code=status.HTTP_201_CREATED)
def report_public_upload(
    upload_id: str,
    payload: UploadReport,
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    item_oid = _oid(upload_id)
    item = db.db.kgm_public_uploads.find_one({"_id": item_oid, "hidden": {"$ne": True}})
    if not item:
        raise HTTPException(status_code=404, detail="Upload not found")
    if item.get("uploader_id") == user["_id"]:
        raise HTTPException(status_code=400, detail="You can delete your own upload instead")
    report = {
        "upload_id": item_oid,
        "reporter_id": user["_id"],
        "reason": _clean_public_text(payload.reason, label="report reason", limit=160),
        "created_at": _now(),
    }
    try:
        db.db.kgm_upload_reports.insert_one(report)
    except DuplicateKeyError:
        return {"ok": True, "already_reported": True, "hidden": False}
    updated = db.db.kgm_public_uploads.find_one_and_update(
        {"_id": item_oid}, {"$inc": {"report_count": 1}}, return_document=ReturnDocument.AFTER
    )
    count = int((updated or {}).get("report_count", 1))
    if count >= 3:
        db.db.kgm_public_uploads.update_one({"_id": item_oid}, {"$set": {"hidden": True, "hidden_at": _now()}})
    return {"ok": True, "hidden": count >= 3}


@router.get("/{upload_id}/file")
def public_upload_file(
    upload_id: str,
    request: Request,
    download: bool = Query(default=False),
    db: Database = Depends(get_database),
) -> StreamingResponse:
    item = db.db.kgm_public_uploads.find_one({"_id": _oid(upload_id), "hidden": {"$ne": True}})
    if not item:
        raise HTTPException(status_code=404, detail="Upload not found")
    media_id = item.get("media_id")
    if not media_id or not db.media.exists(media_id):
        raise HTTPException(status_code=404, detail="Uploaded file is unavailable")
    grid_out = db.media.get(media_id)
    total = int(item.get("size") or grid_out.length)
    content_type = item.get("content_type") or getattr(grid_out, "content_type", None) or "application/octet-stream"
    filename = item.get("filename", "upload").replace('"', "")
    disposition = "attachment" if download or item.get("kind") == "apk" else "inline"
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Disposition": f'{disposition}; filename="{filename}"',
        "Cache-Control": "public, max-age=300",
        "X-Content-Type-Options": "nosniff",
    }
    range_header = request.headers.get("range", "")
    if range_header.startswith("bytes="):
        try:
            raw = range_header.removeprefix("bytes=").split(",", 1)[0]
            start_text, end_text = raw.split("-", 1)
            start = int(start_text) if start_text else 0
            end = int(end_text) if end_text else total - 1
            if start < 0 or end < start or start >= total:
                raise ValueError
            end = min(end, total - 1)
        except (ValueError, TypeError):
            raise HTTPException(status_code=416, detail="Requested byte range is invalid")
        headers["Content-Range"] = f"bytes {start}-{end}/{total}"
        headers["Content-Length"] = str(end - start + 1)
        return StreamingResponse(_grid_chunks(grid_out, start, end), status_code=206, media_type=content_type, headers=headers)
    headers["Content-Length"] = str(total)
    return StreamingResponse(_grid_chunks(grid_out, 0, total - 1), media_type=content_type, headers=headers)
