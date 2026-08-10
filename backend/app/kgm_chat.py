from __future__ import annotations

import re
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from .database import Database, get_database
from .security import create_access_token, decode_access_token, hash_password, verify_password


UTC = timezone.utc
router = APIRouter(prefix="/api/kgm-chat", tags=["KGM Village Chat"])
chat_auth = HTTPBearer(auto_error=False)
_ALLOWED_ROLES = {"Child", "Teen", "Adult"}
_MAX_MESSAGE_LENGTH = 280
_rate_lock = threading.Lock()
_rate_events: dict[str, deque[float]] = defaultdict(deque)
_indexed_databases: set[int] = set()

_LINK_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[^\s@]+@[^\s@]+\.[^\s@]+\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[\s\-()]*){8,}(?!\d)")
_SPACE_RE = re.compile(r"\s+")

_BLOCKED_TERMS = {
    "porn", "nude", "nudes", "sext", "sex chat", "rape", "kill yourself",
    "suicide pact", "meet me alone", "send photo", "send pics", "send number",
}


class KgmRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=64)
    nickname: str = Field(min_length=2, max_length=24)
    role: str = Field(min_length=1, max_length=12)


class KgmLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=64)


class KgmProfileUpdate(BaseModel):
    nickname: str | None = Field(default=None, min_length=2, max_length=24)
    role: str | None = Field(default=None, min_length=1, max_length=12)


class ChatMessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=_MAX_MESSAGE_LENGTH)


class ChatReportCreate(BaseModel):
    reason: str = Field(default="Unsafe or inappropriate", min_length=2, max_length=120)


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime | None) -> str:
    if not value:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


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


def _request_ip(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "unknown")


def _rate_limit(request: Request, bucket: str, max_events: int, window_seconds: int) -> None:
    key = f"{_request_ip(request)}:{bucket}"
    current = time.monotonic()
    with _rate_lock:
        events = _rate_events[key]
        while events and current - events[0] > window_seconds:
            events.popleft()
        if len(events) >= max_events:
            raise HTTPException(status_code=429, detail="Too many attempts. Please try again shortly")
        events.append(current)


def _ensure_indexes(db: Database) -> None:
    key = id(db.db)
    if key in _indexed_databases:
        return
    db.db.kgm_chat_users.create_index("email", unique=True)
    db.db.kgm_chat_messages.create_index([("created_at", -1)])
    db.db.kgm_chat_messages.create_index([("hidden", 1), ("created_at", -1)])
    # Keep the old guest-report index for existing records and add an account-based sparse index.
    db.db.kgm_chat_reports.create_index([("message_id", 1), ("reporter_hash", 1)], unique=True, sparse=True)
    db.db.kgm_chat_reports.create_index([("message_id", 1), ("reporter_id", 1)], unique=True, sparse=True)
    _indexed_databases.add(key)


def _serialize_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(user["_id"]),
        "email": user.get("email", ""),
        "nickname": user.get("nickname", "Village member"),
        "role": user.get("role", "Adult"),
        "email_verified": bool(user.get("email_verified", False)),
        "created_at": _iso(user.get("created_at")),
    }


def _auth_response(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "token": create_access_token(f"kgm:{user['_id']}"),
        "user": _serialize_user(user),
        "verification_required": False,
    }


def _require_chat_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(chat_auth),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    if not credentials:
        raise HTTPException(status_code=401, detail="Please sign in to use Village Chat")
    subject = decode_access_token(credentials.credentials)
    if not subject.startswith("kgm:"):
        raise HTTPException(status_code=401, detail="Please sign in with your KGM account")
    user_id = subject.removeprefix("kgm:")
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=401, detail="Your KGM session is invalid")
    user = db.db.kgm_chat_users.find_one({"_id": ObjectId(user_id), "disabled": {"$ne": True}})
    if not user:
        raise HTTPException(status_code=401, detail="This KGM account is unavailable")
    return user


def _serialize_message(message: dict[str, Any], viewer_id: ObjectId | None = None) -> dict[str, Any]:
    return {
        "id": str(message["_id"]),
        "nickname": message.get("nickname", "Village member"),
        "role": message.get("role", "Adult"),
        "text": message.get("text", ""),
        "created_at": _iso(message.get("created_at")),
        "mine": bool(viewer_id and message.get("author_id") == viewer_id),
    }


@router.get("/health")
def chat_health(db: Database = Depends(get_database)) -> dict[str, Any]:
    db.ping()
    _ensure_indexes(db)
    return {
        "status": "ok",
        "room": "Koratlagudem Village Chat",
        "database": "connected",
        "accounts": "email-password",
        "email_verification": "disabled",
    }


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register_chat_account(
    payload: KgmRegisterRequest,
    request: Request,
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    _rate_limit(request, "register", 8, 60)
    if payload.role not in _ALLOWED_ROLES:
        raise HTTPException(status_code=400, detail="Choose Child, Teen or Adult")
    email = str(payload.email).strip().lower()
    if db.db.kgm_chat_users.find_one({"email": email}):
        raise HTTPException(status_code=409, detail="An account already exists for that email. Please sign in")
    document = {
        "email": email,
        "password_hash": hash_password(payload.password),
        "nickname": _clean_nickname(payload.nickname),
        "role": payload.role,
        "email_verified": False,
        "disabled": False,
        "created_at": _now(),
        "updated_at": _now(),
        "last_login_at": _now(),
    }
    try:
        result = db.db.kgm_chat_users.insert_one(document)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="An account already exists for that email. Please sign in") from exc
    document["_id"] = result.inserted_id
    return _auth_response(document)


@router.post("/auth/login")
def login_chat_account(
    payload: KgmLoginRequest,
    request: Request,
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    _rate_limit(request, "login", 12, 60)
    email = str(payload.email).strip().lower()
    user = db.db.kgm_chat_users.find_one({"email": email})
    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if user.get("disabled"):
        raise HTTPException(status_code=403, detail="This KGM account is disabled")
    db.db.kgm_chat_users.update_one({"_id": user["_id"]}, {"$set": {"last_login_at": _now()}})
    return _auth_response(user)


@router.get("/auth/me")
def get_chat_account(user: dict[str, Any] = Depends(_require_chat_user)) -> dict[str, Any]:
    return _serialize_user(user)


@router.put("/auth/me")
def update_chat_account(
    payload: KgmProfileUpdate,
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    if payload.nickname is not None:
        updates["nickname"] = _clean_nickname(payload.nickname)
    if payload.role is not None:
        if payload.role not in _ALLOWED_ROLES:
            raise HTTPException(status_code=400, detail="Choose Child, Teen or Adult")
        updates["role"] = payload.role
    if not updates:
        return _serialize_user(user)
    updates["updated_at"] = _now()
    updated = db.db.kgm_chat_users.find_one_and_update(
        {"_id": user["_id"]}, {"$set": updates}, return_document=ReturnDocument.AFTER
    )
    return _serialize_user(updated or user)


@router.get("/messages")
def list_chat_messages(
    after: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=80, ge=1, le=120),
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    query: dict[str, Any] = {"hidden": {"$ne": True}}
    if after:
        if not ObjectId.is_valid(after):
            raise HTTPException(status_code=400, detail="Invalid message cursor")
        query["_id"] = {"$gt": ObjectId(after)}
        items = list(db.db.kgm_chat_messages.find(query).sort("_id", 1).limit(limit))
    else:
        items = list(db.db.kgm_chat_messages.find(query).sort("_id", -1).limit(limit))
        items.reverse()
    return {"items": [_serialize_message(item, user["_id"]) for item in items], "room": "Koratlagudem"}


@router.post("/messages", status_code=status.HTTP_201_CREATED)
def create_chat_message(
    payload: ChatMessageCreate,
    request: Request,
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _rate_limit(request, f"message:{user['_id']}", 5, 10)
    document = {
        "author_id": user["_id"],
        "nickname": user.get("nickname", "Village member"),
        "role": user.get("role", "Adult"),
        "text": _clean_message(payload.text),
        "report_count": 0,
        "hidden": False,
        "created_at": _now(),
    }
    result = db.db.kgm_chat_messages.insert_one(document)
    document["_id"] = result.inserted_id
    return _serialize_message(document, user["_id"])


@router.post("/messages/{message_id}/report", status_code=status.HTTP_201_CREATED)
def report_chat_message(
    message_id: str,
    payload: ChatReportCreate,
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(message_id):
        raise HTTPException(status_code=404, detail="Message not found")
    message_oid = ObjectId(message_id)
    message = db.db.kgm_chat_messages.find_one({"_id": message_oid, "hidden": {"$ne": True}})
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    if message.get("author_id") == user["_id"]:
        raise HTTPException(status_code=400, detail="You can delete your own message instead")
    report = {
        "message_id": message_oid,
        "reporter_id": user["_id"],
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
        return_document=ReturnDocument.AFTER,
    )
    report_count = int((updated or {}).get("report_count", 1))
    if report_count >= 3:
        db.db.kgm_chat_messages.update_one({"_id": message_oid}, {"$set": {"hidden": True, "hidden_at": _now()}})
    return {"ok": True, "hidden": report_count >= 3}


@router.post("/messages/{message_id}/delete")
def delete_own_chat_message(
    message_id: str,
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, bool]:
    if not ObjectId.is_valid(message_id):
        raise HTTPException(status_code=404, detail="Message not found")
    result = db.db.kgm_chat_messages.update_one(
        {"_id": ObjectId(message_id), "author_id": user["_id"]},
        {"$set": {"hidden": True, "deleted_by_author": True, "hidden_at": _now()}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Message not found or not yours")
    return {"ok": True}
