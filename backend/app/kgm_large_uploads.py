from __future__ import annotations

import hashlib
import zipfile
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from .database import Database, get_database
from .kgm_chat import _require_chat_user
from .kgm_uploads import (
    _classify_upload,
    _clean_public_text,
    _ensure_indexes,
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

    document = {
        "uploader_id": user["_id"],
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
