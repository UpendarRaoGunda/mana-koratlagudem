from __future__ import annotations

import hashlib
import re
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from .database import Database, get_database


UTC = timezone.utc
router = APIRouter(prefix="/api/kgm-chat", tags=["KGM Village Chat"])
_ALLOWED_ROLES = {"Child", "Teen", "Adult"}
_MAX_MESSAGE_LENGTH = 280
_RATE_WINDOW_SECONDS = 10
_RATE_MAX_MESSAGES = 5
_rate_lock = threading.Lock()
_rate_events: dict[str, deque[float]] = defaultdict(deque)
_indexes_ready = False

# Keep the public room deliberately low-risk: no links, email addresses or phone numbers.
_LINK_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[^\s@]+@[^\s@]+\.[^\s@]+\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[\s\-()]*){8,}(?!\d)")
_SPACE_RE = re.compile(r"\s+")

# Small server-side safety net. It is intentionally conservative and supplements, rather than
# pretends to replace, human reporting/moderation.
_BLOCKED_TERMS = {
    "porn", "nude", "nudes", "sext", "sex chat", "rape", "kill yourself",
    "suicide pact", "meet me alone", "send photo", "send pics", "send number",
}


class ChatMessageCreate(BaseModel):
    nickname: str = Field(min_length=1, max_length=24)
    role: str = Field(min_length=1, max_length=12)
    text: str = Field(min_length=1, max_length=_MAX_MESSAGE_LENGTH)
    client_id: str = Field(min_length=12, max_length=100)


class ChatReportCreate(BaseModel):
    client_id: str = Field(min_length=12, max_length=100)
    reason: str = Field(default="Unsafe or inappropriate", min_length=2, max_length=120)


class ChatDeleteCreate(BaseModel):
    client_id: str = Field(min_length=12, max_length=100)


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime | None) -> str:
    if not value:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _client_hash(client_id: str) -> str:
    return hashlib.sha256(f"kgm-village-chat:{client_id}".encode("utf-8")).hexdigest()


def _clean_nickname(value: str) -> str:
    value = _SPACE_RE.sub(" ", value.strip())
    if not value:
        raise HTTPException(status_code=400, detail="Choose a nickname")
    if _LINK_RE.search(value) or _EMAIL_RE.search(value) or _PHONE_RE.search(value):
        raise HTTPException(status_code=400, detail="Please use only a nickname, not contact information")
    return value[:24]


def _clean_message(value: str) -> str:
    value = _SPACE_RE.sub(" ", value.strip())
    if not value:
        raise HTTPException(status_code=400, detail="Write a message first")
    if _LINK_RE.search(value):
        raise HTTPException(status_code=400, detail="Links are not allowed in Village Chat")
    if _EMAIL_RE.search(value) or _PHONE_RE.search(value):
        raise HTTPException(status_code=400, detail="Please do not share phone numbers or email addresses")
    lowered = value.casefold()
    if any(term in lowered for term in _BLOCKED_TERMS):
        raise HTTPException(status_code=400, detail="That message is not suitable for the village public room")
    return value[:_MAX_MESSAGE_LENGTH]


def _rate_limit(request: Request, client_id: str) -> None:
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "unknown")
    key = f"{ip}:{_client_hash(client_id)[:18]}"
    current = time.monotonic()
    with _rate_lock:
        events = _rate_events[key]
        while events and current - events[0] > _RATE_WINDOW_SECONDS:
            events.popleft()
        if len(events) >= _RATE_MAX_MESSAGES:
            raise HTTPException(status_code=429, detail="Too many messages at once. Try again in a few seconds")
        events.append(current)


def _ensure_indexes(db: Database) -> None:
    global _indexes_ready
    if _indexes_ready:
        return
    db.db.kgm_chat_messages.create_index([("created_at", -1)])
    db.db.kgm_chat_messages.create_index([("hidden", 1), ("created_at", -1)])
    db.db.kgm_chat_reports.create_index([("message_id", 1), ("reporter_hash", 1)], unique=True)
    _indexes_ready = True


def _serialize(message: dict[str, Any], viewer_hash: str | None = None) -> dict[str, Any]:
    return {
        "id": str(message["_id"]),
        "nickname": message.get("nickname", "Village member"),
        "role": message.get("role", "Adult"),
        "text": message.get("text", ""),
        "created_at": _iso(message.get("created_at")),
        "mine": bool(viewer_hash and message.get("client_hash") == viewer_hash),
    }


@router.get("/health")
def chat_health(db: Database = Depends(get_database)) -> dict[str, Any]:
    db.ping()
    _ensure_indexes(db)
    return {"status": "ok", "room": "Koratlagudem Village Chat", "database": "connected"}


@router.get("/messages")
def list_chat_messages(
    client_id: str | None = Query(default=None, max_length=100),
    after: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=80, ge=1, le=120),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    query: dict[str, Any] = {"hidden": {"$ne": True}}
    if after:
        if not ObjectId.is_valid(after):
            raise HTTPException(status_code=400, detail="Invalid message cursor")
        query["_id"] = {"$gt": ObjectId(after)}
        items = list(db.db.kgm_chat_messages.find(query).sort("_id", 1).limit(limit))
    else:
        items = list(db.db.kgm_chat_messages.find(query).sort("_id", -1).limit(limit))
        items.reverse()
    viewer_hash = _client_hash(client_id) if client_id else None
    return {"items": [_serialize(item, viewer_hash) for item in items], "room": "Koratlagudem"}


@router.post("/messages", status_code=status.HTTP_201_CREATED)
def create_chat_message(
    payload: ChatMessageCreate,
    request: Request,
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    if payload.role not in _ALLOWED_ROLES:
        raise HTTPException(status_code=400, detail="Choose Child, Teen or Adult")
    _rate_limit(request, payload.client_id)
    document = {
        "nickname": _clean_nickname(payload.nickname),
        "role": payload.role,
        "text": _clean_message(payload.text),
        "client_hash": _client_hash(payload.client_id),
        "report_count": 0,
        "hidden": False,
        "created_at": _now(),
    }
    result = db.db.kgm_chat_messages.insert_one(document)
    document["_id"] = result.inserted_id
    return _serialize(document, document["client_hash"])


@router.post("/messages/{message_id}/report", status_code=status.HTTP_201_CREATED)
def report_chat_message(
    message_id: str,
    payload: ChatReportCreate,
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    if not ObjectId.is_valid(message_id):
        raise HTTPException(status_code=404, detail="Message not found")
    message_oid = ObjectId(message_id)
    message = db.db.kgm_chat_messages.find_one({"_id": message_oid, "hidden": {"$ne": True}})
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    reporter_hash = _client_hash(payload.client_id)
    if message.get("client_hash") == reporter_hash:
        raise HTTPException(status_code=400, detail="You can delete your own message instead")
    report = {
        "message_id": message_oid,
        "reporter_hash": reporter_hash,
        "reason": _SPACE_RE.sub(" ", payload.reason.strip())[:120],
        "created_at": _now(),
    }
    try:
        db.db.kgm_chat_reports.insert_one(report)
    except DuplicateKeyError:
        return {"ok": True, "already_reported": True}
    updated = db.db.kgm_chat_messages.find_one_and_update(
        {"_id": message_oid},
        {"$inc": {"report_count": 1}},
        return_document=True,
    )
    report_count = int((updated or {}).get("report_count", 1))
    if report_count >= 3:
        db.db.kgm_chat_messages.update_one({"_id": message_oid}, {"$set": {"hidden": True, "hidden_at": _now()}})
    return {"ok": True, "hidden": report_count >= 3}


@router.post("/messages/{message_id}/delete")
def delete_own_chat_message(
    message_id: str,
    payload: ChatDeleteCreate,
    db: Database = Depends(get_database),
) -> dict[str, bool]:
    _ensure_indexes(db)
    if not ObjectId.is_valid(message_id):
        raise HTTPException(status_code=404, detail="Message not found")
    result = db.db.kgm_chat_messages.update_one(
        {"_id": ObjectId(message_id), "client_hash": _client_hash(payload.client_id)},
        {"$set": {"hidden": True, "deleted_by_author": True, "hidden_at": _now()}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Message not found or not yours")
    return {"ok": True}
