from __future__ import annotations

import hashlib
import re
import zipfile
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from .database import Database, get_database
from .kgm_chat import _require_chat_user
from .kgm_uploads import (
    _classify_upload,
    _clean_public_text,
    _ensure_indexes,
    _iso,
    _now,
    _serialize,
    _validate_file_signature,
)


router = APIRouter(prefix="/api/kgm-uploads", tags=["KGM Public Gallery"])

MAX_BYTES = {
    "image": 10 * 1024 * 1024,
    "audio": 25 * 1024 * 1024,
    "video": 500 * 1024 * 1024,
    "apk": 200 * 1024 * 1024,
}
CHUNK_BYTES = 2 * 1024 * 1024
_ALLOWED_KINDS = {"image", "audio", "video", "apk"}


def _serialize_fast(item: dict[str, Any], uploaders: dict[str, dict[str, Any]]) -> dict[str, Any]:
    upload_id = str(item["_id"])
    kind = item.get("kind", "image")
    uploader_id = str(item.get("uploader_id", ""))
    uploader = item.get("uploader_snapshot") or uploaders.get(uploader_id) or {
        "id": uploader_id,
        "nickname": "Village member",
        "role": "Adult",
    }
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
        "uploader": uploader,
        "file_url": f"/api/kgm-uploads/{upload_id}/file",
        "download_url": f"/api/kgm-uploads/{upload_id}/file?download=1",
        "report_count": int(item.get("report_count", 0)),
        "community_warning": "Unverified community APK" if kind == "apk" else None,
    }


@router.get("")
def list_public_uploads_fast(
    kind: str = Query(default="all", max_length=10),
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=60, ge=1, le=120),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    """Fast public gallery list with one batched uploader lookup instead of N+1 queries."""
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
    missing_ids = list({item.get("uploader_id") for item in items if item.get("uploader_id") and not item.get("uploader_snapshot")})
    uploader_map: dict[str, dict[str, Any]] = {}
    if missing_ids:
        for user in db.db.kgm_chat_users.find({"_id": {"$in": missing_ids}}, {"nickname": 1, "role": 1}):
            uid = str(user["_id"])
            uploader_map[uid] = {
                "id": uid,
                "nickname": user.get("nickname", "Village member"),
                "role": user.get("role", "Adult"),
            }

    return {"items": [_serialize_fast(item, uploader_map) for item in items], "public": True}


async def _validate_upload_signature(kind: str, mime: str, filename: str, file: UploadFile) -> None:
    await file.seek(0)
    if kind == "apk":
        try:
            with zipfile.ZipFile(file.file) as archive:
                if "AndroidManifest.xml" not in set(archive.namelist()):
                    raise HTTPException(status_code=415, detail="The selected file does not appear to be a valid Android APK file")
        except HTTPException:
            raise
        except (zipfile.BadZipFile, OSError):
            raise HTTPException(status_code=415, detail="The selected file does not appear to be a valid Android APK file")
        finally:
            await file.seek(0)
        return

    head = await file.read(64)
    await file.seek(0)
    _validate_file_signature(kind, mime, filename, head)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_large_public_upload(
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
    declared_size = getattr(file, "size", None)
    if isinstance(declared_size, int) and declared_size > cap:
        raise HTTPException(status_code=413, detail=f"{kind.title()} uploads must be {cap // (1024 * 1024)} MB or smaller")

    await _validate_upload_signature(kind, normalized_type, file.filename, file)
    safe_title = _clean_public_text(title, label="title", limit=100)
    safe_description = _clean_public_text(description, label="description", limit=500, allow_empty=True)

    digest_builder = hashlib.sha256()
    total = 0
    grid_in = db.media.new_file(
        filename=file.filename,
        content_type=normalized_type,
        metadata={"kgm_public": True, "kind": kind, "uploader_id": str(user["_id"])},
    )
    media_id = grid_in._id

    try:
        while True:
            chunk = await file.read(CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            if total > cap:
                raise HTTPException(status_code=413, detail=f"{kind.title()} uploads must be {cap // (1024 * 1024)} MB or smaller")
            digest_builder.update(chunk)
            grid_in.write(chunk)
        if total == 0:
            raise HTTPException(status_code=400, detail="That file is empty")
        grid_in.close()
    except Exception:
        try:
            if not grid_in.closed:
                grid_in.close()
        except Exception:
            pass
        if db.media.exists(media_id):
            db.media.delete(media_id)
        raise

    digest = digest_builder.hexdigest()
    db.db["media.files"].update_one({"_id": media_id}, {"$set": {"metadata.sha256": digest}})

    uploader_snapshot = {
        "id": str(user["_id"]),
        "nickname": user.get("nickname", "Village member"),
        "role": user.get("role", "Adult"),
    }
    document = {
        "uploader_id": user["_id"],
        "uploader_snapshot": uploader_snapshot,
        "title": safe_title,
        "description": safe_description,
        "kind": kind,
        "content_type": normalized_type,
        "filename": file.filename[:180],
        "size": total,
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
