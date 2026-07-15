from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

from bson import ObjectId
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from .config import get_settings
from .database import Database, get_database
from .schemas import CommentCreate, LoginRequest, MessageCreate, ProfileUpdate, RegisterRequest, ReportCreate
from .security import create_access_token, decode_access_token, hash_password, verify_password


UTC = timezone.utc
auth_scheme = HTTPBearer(auto_error=False)
POST_KINDS = {"COMMUNITY", "ALERT", "MARKET", "EVENT", "FARM", "ACHIEVEMENT", "STORY"}
MEDIA_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif", "video/mp4", "video/webm"}
APK_PATH = Path(__file__).resolve().parents[1] / "downloads" / "ManaKoratlagudem.apk"


def now() -> datetime:
    return datetime.now(UTC)


def oid(value: str, label: str = "resource") -> ObjectId:
    if not ObjectId.is_valid(value):
        raise HTTPException(status_code=404, detail=f"That {label} was not found")
    return ObjectId(value)


def iso(value: datetime | None) -> str:
    if not value:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def avatar_url(user: dict[str, Any]) -> str | None:
    media_id = user.get("avatar_media_id")
    return f"/api/media/{media_id}" if media_id else None


def serialize_user(user: dict[str, Any], viewer: dict[str, Any] | None = None, private: bool = False) -> dict[str, Any]:
    followers = user.get("followers", [])
    following = user.get("following", [])
    result = {
        "id": str(user["_id"]),
        "display_name": user.get("display_name", "Village member"),
        "handle": user.get("handle", "member"),
        "bio": user.get("bio", ""),
        "location": user.get("location", "Koratlagudem"),
        "avatar_url": avatar_url(user),
        "verified": bool(user.get("verified", False)),
        "followers_count": len(followers),
        "following_count": len(following),
        "is_following": bool(viewer and user["_id"] in viewer.get("following", [])),
        "is_self": bool(viewer and user["_id"] == viewer["_id"]),
        "created_at": iso(user.get("created_at")),
    }
    if private:
        result["email"] = user.get("email", "")
    return result


def serialize_post(db: Database, post: dict[str, Any], viewer: dict[str, Any]) -> dict[str, Any]:
    author = db.db.users.find_one({"_id": post["author_id"]})
    if not author:
        author = {"_id": post["author_id"], "display_name": "Deleted member", "handle": "deleted", "followers": [], "following": []}
    likes = post.get("liked_by", [])
    saves = post.get("saved_by", [])
    media_id = post.get("media_id")
    return {
        "id": str(post["_id"]),
        "author": serialize_user(author, viewer),
        "kind": post.get("kind", "COMMUNITY"),
        "caption": post.get("caption", ""),
        "location": post.get("location", "Koratlagudem"),
        "visibility": post.get("visibility", "VILLAGE"),
        "created_at": iso(post.get("created_at")),
        "likes_count": len(likes),
        "comments_count": int(post.get("comments_count", 0)),
        "liked": viewer["_id"] in likes,
        "saved": viewer["_id"] in saves,
        "media_url": f"/api/media/{media_id}" if media_id else None,
        "media_type": post.get("media_type"),
        "mine": post["author_id"] == viewer["_id"],
    }


def serialize_comment(db: Database, comment: dict[str, Any], viewer: dict[str, Any]) -> dict[str, Any]:
    author = db.db.users.find_one({"_id": comment["author_id"]})
    return {
        "id": str(comment["_id"]),
        "author": serialize_user(author, viewer) if author else None,
        "text": comment.get("text", ""),
        "created_at": iso(comment.get("created_at")),
        "mine": comment["author_id"] == viewer["_id"],
    }


def create_notification(db: Database, user_id: ObjectId, actor_id: ObjectId, kind: str, message: str, target_id: ObjectId | None = None) -> None:
    if user_id == actor_id:
        return
    db.db.notifications.insert_one({
        "user_id": user_id,
        "actor_id": actor_id,
        "kind": kind,
        "message": message,
        "target_id": target_id,
        "read": False,
        "created_at": now(),
    })


def require_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(auth_scheme),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    if not credentials:
        raise HTTPException(status_code=401, detail="Please sign in to continue", headers={"WWW-Authenticate": "Bearer"})
    user_id = decode_access_token(credentials.credentials)
    user = db.db.users.find_one({"_id": oid(user_id, "account")})
    if not user or user.get("disabled"):
        raise HTTPException(status_code=401, detail="This account is unavailable")
    return user


def auth_response(user: dict[str, Any]) -> dict[str, Any]:
    return {"token": create_access_token(str(user["_id"])), "user": serialize_user(user, user, private=True)}


def create_app() -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        database = get_database()
        database.ping()
        database.ensure_indexes()
        yield

    app = FastAPI(
        title="Mana Koratlagudem API",
        version="1.0.0",
        description="Live community social API for Koratlagudem.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=settings.allowed_origins != ["*"],
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.get("/")
    def root() -> dict[str, str]:
        return {"name": "Mana Koratlagudem API", "status": "live", "docs": "/docs"}

    @app.get("/api/health")
    def health(db: Database = Depends(get_database)) -> dict[str, Any]:
        db.ping()
        return {"status": "ok", "database": "connected", "time": iso(now())}

    @app.get("/downloads/ManaKoratlagudem.apk", include_in_schema=False)
    def download_android_app() -> FileResponse:
        if not APK_PATH.is_file():
            raise HTTPException(status_code=404, detail="Android app package is unavailable")
        return FileResponse(
            APK_PATH,
            media_type="application/vnd.android.package-archive",
            filename="ManaKoratlagudem.apk",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    @app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
    def register(payload: RegisterRequest, db: Database = Depends(get_database)) -> dict[str, Any]:
        document = {
            "email": payload.email.lower(),
            "password_hash": hash_password(payload.password),
            "display_name": payload.display_name.strip(),
            "handle": payload.handle,
            "bio": "",
            "location": "Koratlagudem",
            "followers": [],
            "following": [],
            "verified": False,
            "disabled": False,
            "created_at": now(),
            "updated_at": now(),
        }
        try:
            result = db.db.users.insert_one(document)
        except DuplicateKeyError as exc:
            raise HTTPException(status_code=409, detail="That email or handle is already registered") from exc
        document["_id"] = result.inserted_id
        return auth_response(document)

    @app.post("/api/auth/login")
    def login(payload: LoginRequest, db: Database = Depends(get_database)) -> dict[str, Any]:
        user = db.db.users.find_one({"email": payload.email.lower()})
        if not user or not verify_password(payload.password, user.get("password_hash", "")):
            raise HTTPException(status_code=401, detail="Incorrect email or password")
        if user.get("disabled"):
            raise HTTPException(status_code=403, detail="This account has been disabled")
        return auth_response(user)

    @app.get("/api/users/me")
    def get_me(user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
        return serialize_user(user, user, private=True)

    @app.put("/api/users/me")
    def update_me(
        payload: ProfileUpdate,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        clean: dict[str, Any] = {}
        for key, value in updates.items():
            if value is not None:
                clean[key] = value.strip()
        if not clean:
            return serialize_user(user, user, private=True)
        clean["updated_at"] = now()
        updated = db.db.users.find_one_and_update(
            {"_id": user["_id"]}, {"$set": clean}, return_document=ReturnDocument.AFTER
        )
        return serialize_user(updated, updated, private=True)

    @app.post("/api/users/me/avatar")
    async def update_avatar(
        avatar: UploadFile = File(...),
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        if avatar.content_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise HTTPException(status_code=415, detail="Avatar must be a JPEG, PNG or WebP image")
        content = await avatar.read(settings.max_media_bytes + 1)
        if len(content) > settings.max_media_bytes:
            raise HTTPException(status_code=413, detail="Avatar is too large")
        old_id = user.get("avatar_media_id")
        media_id = db.media.put(content, filename=avatar.filename or "avatar", content_type=avatar.content_type)
        updated = db.db.users.find_one_and_update(
            {"_id": user["_id"]}, {"$set": {"avatar_media_id": media_id, "updated_at": now()}}, return_document=ReturnDocument.AFTER
        )
        if old_id and db.media.exists(old_id):
            db.media.delete(old_id)
        return serialize_user(updated, updated, private=True)

    @app.get("/api/users/{user_id}")
    def get_user(
        user_id: str,
        viewer: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        profile = db.db.users.find_one({"_id": oid(user_id, "profile"), "disabled": {"$ne": True}})
        if not profile:
            raise HTTPException(status_code=404, detail="That profile was not found")
        result = serialize_user(profile, viewer)
        result["posts_count"] = db.db.posts.count_documents({"author_id": profile["_id"]})
        return result

    @app.get("/api/users/{user_id}/posts")
    def user_posts(
        user_id: str,
        viewer: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        profile_id = oid(user_id, "profile")
        if not db.db.users.find_one({"_id": profile_id, "disabled": {"$ne": True}}):
            raise HTTPException(status_code=404, detail="That profile was not found")
        posts = db.db.posts.find({"author_id": profile_id, "kind": {"$ne": "STORY"}}).sort("created_at", -1).limit(100)
        return {"items": [serialize_post(db, post, viewer) for post in posts]}

    @app.post("/api/users/{user_id}/follow")
    def toggle_follow(
        user_id: str,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        target_id = oid(user_id, "profile")
        if target_id == user["_id"]:
            raise HTTPException(status_code=400, detail="You cannot follow yourself")
        target = db.db.users.find_one({"_id": target_id, "disabled": {"$ne": True}})
        if not target:
            raise HTTPException(status_code=404, detail="That profile was not found")
        following = target_id in user.get("following", [])
        if following:
            db.db.users.update_one({"_id": user["_id"]}, {"$pull": {"following": target_id}})
            db.db.users.update_one({"_id": target_id}, {"$pull": {"followers": user["_id"]}})
        else:
            db.db.users.update_one({"_id": user["_id"]}, {"$addToSet": {"following": target_id}})
            db.db.users.update_one({"_id": target_id}, {"$addToSet": {"followers": user["_id"]}})
            create_notification(db, target_id, user["_id"], "FOLLOW", f"@{user['handle']} started following you", user["_id"])
        return {"following": not following}

    @app.get("/api/feed")
    def feed(
        limit: int = Query(default=30, ge=1, le=100),
        before: str | None = None,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        query: dict[str, Any] = {"kind": {"$ne": "STORY"}}
        if before:
            try:
                query["created_at"] = {"$lt": datetime.fromisoformat(before.replace("Z", "+00:00"))}
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Invalid pagination timestamp") from exc
        posts = list(db.db.posts.find(query).sort("created_at", -1).limit(limit))
        return {"items": [serialize_post(db, post, user) for post in posts], "next": iso(posts[-1]["created_at"]) if len(posts) == limit else None}

    @app.get("/api/stories")
    def stories(user: dict[str, Any] = Depends(require_user), db: Database = Depends(get_database)) -> dict[str, Any]:
        cutoff = now() - timedelta(hours=24)
        posts = db.db.posts.find({"kind": "STORY", "created_at": {"$gte": cutoff}}).sort("created_at", -1)
        return {"items": [serialize_post(db, post, user) for post in posts]}

    @app.get("/api/saved")
    def saved_posts(user: dict[str, Any] = Depends(require_user), db: Database = Depends(get_database)) -> dict[str, Any]:
        posts = db.db.posts.find({"saved_by": user["_id"], "kind": {"$ne": "STORY"}}).sort("created_at", -1).limit(100)
        return {"items": [serialize_post(db, post, user) for post in posts]}

    @app.get("/api/explore")
    def explore(
        q: str = Query(default="", max_length=80),
        kind: str | None = None,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        post_query: dict[str, Any] = {"kind": {"$ne": "STORY"}}
        if kind and kind.upper() in POST_KINDS:
            post_query["kind"] = kind.upper()
        if q.strip():
            pattern = {"$regex": q.strip(), "$options": "i"}
            post_query["$or"] = [{"caption": pattern}, {"location": pattern}]
            user_query = {"$or": [{"display_name": pattern}, {"handle": pattern}], "disabled": {"$ne": True}}
            users = list(db.db.users.find(user_query).limit(20))
        else:
            users = []
        posts = list(db.db.posts.find(post_query).sort("created_at", -1).limit(60))
        return {"posts": [serialize_post(db, post, user) for post in posts], "users": [serialize_user(item, user) for item in users]}

    @app.post("/api/posts", status_code=status.HTTP_201_CREATED)
    async def create_post(
        caption: str = Form(..., min_length=1, max_length=2000),
        kind: str = Form("COMMUNITY"),
        location: str = Form("Koratlagudem", max_length=80),
        visibility: str = Form("VILLAGE"),
        media: UploadFile | None = File(default=None),
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        normalized_kind = kind.upper()
        if normalized_kind not in POST_KINDS:
            raise HTTPException(status_code=400, detail="Unsupported post type")
        normalized_visibility = visibility.upper()
        if normalized_visibility not in {"VILLAGE", "PUBLIC"}:
            raise HTTPException(status_code=400, detail="Visibility must be VILLAGE or PUBLIC")
        media_id = None
        media_type = None
        if media and media.filename:
            if media.content_type not in MEDIA_TYPES:
                raise HTTPException(status_code=415, detail="Unsupported image or video type")
            content = await media.read(settings.max_media_bytes + 1)
            if len(content) > settings.max_media_bytes:
                raise HTTPException(status_code=413, detail="Media must be 10 MB or smaller")
            media_id = db.media.put(content, filename=media.filename, content_type=media.content_type)
            media_type = media.content_type
        document = {
            "author_id": user["_id"],
            "caption": caption.strip(),
            "kind": normalized_kind,
            "location": location.strip() or "Koratlagudem",
            "visibility": normalized_visibility,
            "media_id": media_id,
            "media_type": media_type,
            "liked_by": [],
            "saved_by": [],
            "comments_count": 0,
            "created_at": now(),
            "updated_at": now(),
        }
        result = db.db.posts.insert_one(document)
        document["_id"] = result.inserted_id
        return serialize_post(db, document, user)

    @app.delete("/api/posts/{post_id}")
    def delete_post(
        post_id: str,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, bool]:
        post = db.db.posts.find_one({"_id": oid(post_id, "post"), "author_id": user["_id"]})
        if not post:
            raise HTTPException(status_code=404, detail="Post not found or not owned by you")
        if post.get("media_id") and db.media.exists(post["media_id"]):
            db.media.delete(post["media_id"])
        db.db.comments.delete_many({"post_id": post["_id"]})
        db.db.posts.delete_one({"_id": post["_id"]})
        return {"ok": True}

    @app.post("/api/posts/{post_id}/like")
    def toggle_like(
        post_id: str,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        post_oid = oid(post_id, "post")
        post = db.db.posts.find_one({"_id": post_oid})
        if not post:
            raise HTTPException(status_code=404, detail="That post was not found")
        liked = user["_id"] in post.get("liked_by", [])
        operation = {"$pull": {"liked_by": user["_id"]}} if liked else {"$addToSet": {"liked_by": user["_id"]}}
        updated = db.db.posts.find_one_and_update({"_id": post_oid}, operation, return_document=ReturnDocument.AFTER)
        if not liked:
            create_notification(db, post["author_id"], user["_id"], "LIKE", f"@{user['handle']} liked your post", post_oid)
        return {"liked": not liked, "likes_count": len(updated.get("liked_by", []))}

    @app.post("/api/posts/{post_id}/save")
    def toggle_save(
        post_id: str,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        post_oid = oid(post_id, "post")
        post = db.db.posts.find_one({"_id": post_oid})
        if not post:
            raise HTTPException(status_code=404, detail="That post was not found")
        saved = user["_id"] in post.get("saved_by", [])
        operation = {"$pull": {"saved_by": user["_id"]}} if saved else {"$addToSet": {"saved_by": user["_id"]}}
        updated = db.db.posts.find_one_and_update({"_id": post_oid}, operation, return_document=ReturnDocument.AFTER)
        return {"saved": not saved, "saves_count": len(updated.get("saved_by", []))}

    @app.get("/api/posts/{post_id}/comments")
    def list_comments(
        post_id: str,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        post_oid = oid(post_id, "post")
        if not db.db.posts.find_one({"_id": post_oid}):
            raise HTTPException(status_code=404, detail="That post was not found")
        comments = db.db.comments.find({"post_id": post_oid}).sort("created_at", 1).limit(300)
        return {"items": [serialize_comment(db, comment, user) for comment in comments]}

    @app.post("/api/posts/{post_id}/comments", status_code=status.HTTP_201_CREATED)
    def add_comment(
        post_id: str,
        payload: CommentCreate,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        post_oid = oid(post_id, "post")
        post = db.db.posts.find_one({"_id": post_oid})
        if not post:
            raise HTTPException(status_code=404, detail="That post was not found")
        document = {"post_id": post_oid, "author_id": user["_id"], "text": payload.text.strip(), "created_at": now()}
        result = db.db.comments.insert_one(document)
        document["_id"] = result.inserted_id
        db.db.posts.update_one({"_id": post_oid}, {"$inc": {"comments_count": 1}})
        create_notification(db, post["author_id"], user["_id"], "COMMENT", f"@{user['handle']} commented on your post", post_oid)
        return serialize_comment(db, document, user)

    @app.get("/api/notifications")
    def notifications(
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        items = []
        for notification in db.db.notifications.find({"user_id": user["_id"]}).sort("created_at", -1).limit(100):
            actor = db.db.users.find_one({"_id": notification.get("actor_id")})
            items.append({
                "id": str(notification["_id"]),
                "kind": notification.get("kind", "INFO"),
                "message": notification.get("message", ""),
                "actor": serialize_user(actor, user) if actor else None,
                "target_id": str(notification["target_id"]) if notification.get("target_id") else None,
                "read": bool(notification.get("read", False)),
                "created_at": iso(notification.get("created_at")),
            })
        return {"items": items, "unread_count": sum(1 for item in items if not item["read"])}

    @app.post("/api/notifications/read")
    def mark_notifications_read(
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, bool]:
        db.db.notifications.update_many({"user_id": user["_id"], "read": False}, {"$set": {"read": True}})
        return {"ok": True}

    @app.get("/api/conversations")
    def conversations(
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        result: list[dict[str, Any]] = []
        seen: set[ObjectId] = set()
        messages = db.db.messages.find({"participants": user["_id"]}).sort("created_at", -1).limit(1000)
        for message in messages:
            peer_id = next((item for item in message["participants"] if item != user["_id"]), None)
            if not peer_id or peer_id in seen:
                continue
            seen.add(peer_id)
            peer = db.db.users.find_one({"_id": peer_id})
            if not peer:
                continue
            unread = db.db.messages.count_documents({"sender_id": peer_id, "recipient_id": user["_id"], "read": False})
            result.append({
                "id": str(peer_id),
                "person": serialize_user(peer, user),
                "preview": message.get("text", ""),
                "created_at": iso(message.get("created_at")),
                "unread_count": unread,
            })
        return {"items": result}

    @app.get("/api/conversations/{peer_id}/messages")
    def list_messages(
        peer_id: str,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        peer_oid = oid(peer_id, "profile")
        if not db.db.users.find_one({"_id": peer_oid}):
            raise HTTPException(status_code=404, detail="That profile was not found")
        participants = sorted([user["_id"], peer_oid], key=str)
        messages = list(db.db.messages.find({"participants": participants}).sort("created_at", 1).limit(500))
        db.db.messages.update_many({"sender_id": peer_oid, "recipient_id": user["_id"], "read": False}, {"$set": {"read": True}})
        return {"items": [{
            "id": str(message["_id"]),
            "text": message.get("text", ""),
            "mine": message["sender_id"] == user["_id"],
            "created_at": iso(message.get("created_at")),
            "read": bool(message.get("read", False)),
        } for message in messages]}

    @app.post("/api/conversations/{peer_id}/messages", status_code=status.HTTP_201_CREATED)
    def send_message(
        peer_id: str,
        payload: MessageCreate,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        peer_oid = oid(peer_id, "profile")
        if peer_oid == user["_id"]:
            raise HTTPException(status_code=400, detail="Choose another village member")
        peer = db.db.users.find_one({"_id": peer_oid, "disabled": {"$ne": True}})
        if not peer:
            raise HTTPException(status_code=404, detail="That profile was not found")
        document = {
            "participants": sorted([user["_id"], peer_oid], key=str),
            "sender_id": user["_id"],
            "recipient_id": peer_oid,
            "text": payload.text.strip(),
            "read": False,
            "created_at": now(),
        }
        result = db.db.messages.insert_one(document)
        document["_id"] = result.inserted_id
        create_notification(db, peer_oid, user["_id"], "MESSAGE", f"New message from @{user['handle']}", user["_id"])
        return {"id": str(document["_id"]), "text": document["text"], "mine": True, "created_at": iso(document["created_at"]), "read": False}

    @app.post("/api/reports", status_code=status.HTTP_201_CREATED)
    def create_report(
        payload: ReportCreate,
        user: dict[str, Any] = Depends(require_user),
        db: Database = Depends(get_database),
    ) -> dict[str, Any]:
        document = {
            "reporter_id": user["_id"],
            "target_type": payload.target_type,
            "target_id": payload.target_id,
            "reason": payload.reason.strip(),
            "status": "OPEN",
            "created_at": now(),
        }
        result = db.db.reports.insert_one(document)
        return {"id": str(result.inserted_id), "status": "OPEN"}

    @app.get("/api/media/{media_id}")
    def get_media(media_id: str, db: Database = Depends(get_database)) -> StreamingResponse:
        media_oid = oid(media_id, "media")
        if not db.media.exists(media_oid):
            raise HTTPException(status_code=404, detail="Media not found")
        item = db.media.get(media_oid)
        headers = {"Cache-Control": "public, max-age=86400", "Content-Length": str(item.length)}
        return StreamingResponse(BytesIO(item.read()), media_type=item.content_type or "application/octet-stream", headers=headers)

    return app


app = create_app()
