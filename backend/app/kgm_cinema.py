from __future__ import annotations

import mimetypes
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from .database import Database, get_database
from .kgm_chat import _require_chat_user


UTC = timezone.utc
router = APIRouter(prefix="/api/kgm-cinema", tags=["KGM Science Cinema"])

_ALLOWED_CATEGORIES = {
    "Space", "Physics", "Biology", "Earth", "Technology", "Mathematics",
    "Medicine", "Engineering", "Scientists", "Kids Science", "Telugu Science",
}
_ALLOWED_LICENSES = {"public-domain", "cc-by", "cc-by-sa", "nasa", "permission"}
_ALLOWED_VIDEO_TYPES = {"video/mp4": ".mp4", "video/webm": ".webm"}
_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,32}$")
_indexed_databases: set[int] = set()


SEED_MOVIES: list[dict[str, Any]] = [
    {
        "_id": "nasa-webb-intro",
        "title": "An Introduction to the James Webb Space Telescope",
        "description": "A NASA introduction to Webb, its engineering, infrared vision and the questions it was built to answer.",
        "category": "Space",
        "source": "youtube",
        "youtube_id": "YF22Ba-xrk8",
        "channel": "NASA / Webb",
        "age_rating": "8+",
        "duration_label": "Science film",
        "language": "English",
        "topics": ["infrared light", "telescopes", "galaxies", "exoplanets"],
        "learn": ["Why Webb observes infrared light", "How a space telescope is engineered", "How Webb studies the early universe"],
        "attribution": "NASA",
        "source_page": "https://science.nasa.gov/mission/webb/webb-videos/",
        "download_allowed": False,
        "featured": True,
        "like_count": 0,
        "hidden": False,
    },
    {
        "_id": "nasa-webb-29-days",
        "title": "29 Days on the Edge",
        "description": "NASA's film about Webb's high-stakes journey from launch through the sequence of deployments that transformed it into an observatory.",
        "category": "Engineering",
        "source": "youtube",
        "youtube_id": "uUAvXYW5bmI",
        "channel": "NASA / Webb",
        "age_rating": "10+",
        "duration_label": "Documentary",
        "language": "English",
        "topics": ["deployment", "mechanical engineering", "space systems", "risk"],
        "learn": ["How complex spacecraft deployments are sequenced", "Why redundancy matters", "How engineers manage mission risk"],
        "attribution": "NASA",
        "source_page": "https://science.nasa.gov/mission/webb/webb-videos/",
        "download_allowed": False,
        "featured": True,
        "like_count": 0,
        "hidden": False,
    },
    {
        "_id": "nasa-webb-elements",
        "title": "Elements of Webb",
        "description": "A NASA engineering series about why Webb uses particular materials and how mass, temperature and structure shape spacecraft design.",
        "category": "Engineering",
        "source": "youtube",
        "youtube_id": "6Om0DMLPsGY",
        "youtube_playlist_id": "PLcy1hEnsejK3EDfSGM2-i30uPtx6j18yI",
        "channel": "NASA / Webb",
        "age_rating": "10+",
        "duration_label": "Series",
        "language": "English",
        "topics": ["materials science", "thermal engineering", "structures", "spacecraft"],
        "learn": ["How engineers choose materials", "Why thermal behavior matters in space", "How structure and mass are balanced"],
        "attribution": "NASA",
        "source_page": "https://science.nasa.gov/mission/webb/webb-videos/",
        "download_allowed": False,
        "featured": False,
        "like_count": 0,
        "hidden": False,
    },
    {
        "_id": "nasa-artemis-deep-space",
        "title": "Pushing Farther Into Deep Space",
        "description": "A narrated NASA mission overview explaining the technology and exploration goals that became Artemis I.",
        "category": "Space",
        "source": "youtube",
        "youtube_id": "XcPtQYalkcs",
        "channel": "NASA",
        "age_rating": "8+",
        "duration_label": "8 min",
        "language": "English",
        "topics": ["Moon", "Orion", "rockets", "deep space"],
        "learn": ["How lunar missions are planned", "What Orion and SLS do", "Why deep-space testing matters"],
        "attribution": "NASA",
        "source_page": "https://www.nasa.gov/general/artemis-i-media-resources/",
        "download_allowed": False,
        "featured": True,
        "like_count": 0,
        "hidden": False,
    },
    {
        "_id": "nasa-artemis-overview",
        "title": "Artemis I Mission Overview",
        "description": "NASA's concise overview of the Artemis I flight test and the systems used to send Orion around the Moon and back.",
        "category": "Space",
        "source": "youtube",
        "youtube_id": "37tnhg4H5Xo",
        "channel": "NASA",
        "age_rating": "8+",
        "duration_label": "Mission overview",
        "language": "English",
        "topics": ["Moon", "flight test", "Orion", "SLS"],
        "learn": ["What Artemis I tested", "How a lunar flight is structured", "Why uncrewed tests precede crewed missions"],
        "attribution": "NASA",
        "source_page": "https://www.nasa.gov/general/artemis-i-media-resources/",
        "download_allowed": False,
        "featured": False,
        "like_count": 0,
        "hidden": False,
    },
    {
        "_id": "nasa-our-alien-earth",
        "title": "Our Alien Earth",
        "description": "A NASA astrobiology series following scientists into extreme environments on Earth to understand worlds beyond our planet.",
        "category": "Biology",
        "source": "youtube_playlist",
        "youtube_playlist_id": "PL2vV9BqKn2zetWsQiFpVwr69BzbKjLOTw",
        "channel": "NASA",
        "age_rating": "10+",
        "duration_label": "Series",
        "language": "English",
        "topics": ["astrobiology", "extremophiles", "planetary analogs", "life"],
        "learn": ["What astrobiology studies", "How Earth environments can resemble other worlds", "How field science informs space missions"],
        "attribution": "NASA",
        "source_page": "https://science.nasa.gov/astrobiology/multimedia/our-alien-earth/",
        "download_allowed": False,
        "featured": True,
        "like_count": 0,
        "hidden": False,
    },
]


class ProgressUpdate(BaseModel):
    seconds: float = Field(ge=0, le=1000000)
    duration: float | None = Field(default=None, ge=0, le=1000000)


class PlaylistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=40)


class YoutubeMovieCreate(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=2, max_length=800)
    category: str
    youtube_id: str | None = None
    youtube_playlist_id: str | None = None
    channel: str = Field(default="", max_length=80)
    age_rating: str = Field(default="All ages", max_length=20)
    duration_label: str = Field(default="", max_length=40)
    language: str = Field(default="English", max_length=40)
    topics: list[str] = Field(default_factory=list, max_length=8)
    learn: list[str] = Field(default_factory=list, max_length=6)
    attribution: str = Field(default="", max_length=160)
    source_page: str = Field(default="", max_length=500)
    stem_confirmed: bool
    embed_confirmed: bool


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime | None) -> str:
    if not value:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _storage_dir() -> Path:
    return Path(os.getenv("KGM_CINEMA_STORAGE_DIR", "/var/data/kgm-cinema"))


def _admin_emails() -> set[str]:
    raw = os.getenv("KGM_CINEMA_ADMIN_EMAILS", "")
    return {item.strip().casefold() for item in raw.split(",") if item.strip()}


def _require_cinema_admin(user: dict[str, Any] = Depends(_require_chat_user)) -> dict[str, Any]:
    if user.get("email", "").casefold() not in _admin_emails():
        raise HTTPException(status_code=403, detail="Science Cinema curation is limited to KGM admins")
    return user


def _clean_category(value: str) -> str:
    for item in _ALLOWED_CATEGORIES:
        if item.casefold() == value.strip().casefold():
            return item
    raise HTTPException(status_code=400, detail="Choose a STEM category")


def _ensure_indexes(db: Database) -> None:
    key = id(db.db)
    if key in _indexed_databases:
        return
    db.db.kgm_cinema_movies.create_index([("hidden", 1), ("featured", -1), ("created_at", -1)])
    db.db.kgm_cinema_movies.create_index([("category", 1), ("hidden", 1)])
    db.db.kgm_cinema_likes.create_index([("user_id", 1), ("movie_id", 1)], unique=True)
    db.db.kgm_cinema_progress.create_index([("user_id", 1), ("movie_id", 1)], unique=True)
    db.db.kgm_cinema_playlists.create_index([("user_id", 1), ("updated_at", -1)])
    for seed in SEED_MOVIES:
        doc = dict(seed)
        doc.setdefault("created_at", _now())
        db.db.kgm_cinema_movies.update_one({"_id": doc["_id"]}, {"$setOnInsert": doc}, upsert=True)
    _indexed_databases.add(key)


def _serialize_movie(movie: dict[str, Any]) -> dict[str, Any]:
    movie_id = str(movie["_id"])
    source = movie.get("source", "youtube")
    result = {
        "id": movie_id,
        "title": movie.get("title", "Science film"),
        "description": movie.get("description", ""),
        "category": movie.get("category", "Space"),
        "source": source,
        "youtube_id": movie.get("youtube_id"),
        "youtube_playlist_id": movie.get("youtube_playlist_id"),
        "channel": movie.get("channel", ""),
        "age_rating": movie.get("age_rating", "All ages"),
        "duration_label": movie.get("duration_label", ""),
        "language": movie.get("language", "English"),
        "topics": movie.get("topics", []),
        "learn": movie.get("learn", []),
        "attribution": movie.get("attribution", ""),
        "source_page": movie.get("source_page", ""),
        "featured": bool(movie.get("featured", False)),
        "like_count": int(movie.get("like_count", 0)),
        "download_allowed": bool(movie.get("download_allowed", False)),
        "created_at": _iso(movie.get("created_at")),
    }
    if source == "render":
        result["stream_url"] = f"/api/kgm-cinema/movies/{quote(movie_id)}/stream"
        if result["download_allowed"]:
            result["download_url"] = f"/api/kgm-cinema/movies/{quote(movie_id)}/stream?download=1"
    return result


@router.get("/movies")
def list_movies(
    category: str | None = Query(default=None),
    source: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=80, ge=1, le=120),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    query: dict[str, Any] = {"hidden": {"$ne": True}}
    if category and category.casefold() != "all":
        query["category"] = _clean_category(category)
    if source and source.casefold() != "all":
        query["source"] = source
    if q:
        pattern = re.escape(q.strip())
        query["$or"] = [
            {"title": {"$regex": pattern, "$options": "i"}},
            {"description": {"$regex": pattern, "$options": "i"}},
            {"topics": {"$regex": pattern, "$options": "i"}},
        ]
    items = list(db.db.kgm_cinema_movies.find(query).sort([("featured", -1), ("created_at", -1)]).limit(limit))
    return {"items": [_serialize_movie(item) for item in items], "categories": sorted(_ALLOWED_CATEGORIES)}


@router.get("/movies/{movie_id}")
def get_movie(movie_id: str, db: Database = Depends(get_database)) -> dict[str, Any]:
    _ensure_indexes(db)
    movie = db.db.kgm_cinema_movies.find_one({"_id": movie_id, "hidden": {"$ne": True}})
    if not movie:
        raise HTTPException(status_code=404, detail="Science film not found")
    return _serialize_movie(movie)


@router.get("/me")
def get_my_cinema(user: dict[str, Any] = Depends(_require_chat_user), db: Database = Depends(get_database)) -> dict[str, Any]:
    _ensure_indexes(db)
    user_id = user["_id"]
    likes = [item["movie_id"] for item in db.db.kgm_cinema_likes.find({"user_id": user_id}, {"movie_id": 1})]
    progress = {
        item["movie_id"]: {
            "seconds": float(item.get("seconds", 0)),
            "duration": float(item.get("duration", 0) or 0),
            "completed": bool(item.get("completed", False)),
            "updated_at": _iso(item.get("updated_at")),
        }
        for item in db.db.kgm_cinema_progress.find({"user_id": user_id})
    }
    playlists = []
    for item in db.db.kgm_cinema_playlists.find({"user_id": user_id}).sort("updated_at", -1):
        playlists.append({"id": str(item["_id"]), "name": item.get("name", "My STEM List"), "movie_ids": item.get("movie_ids", [])})
    return {
        "liked_ids": likes,
        "progress": progress,
        "playlists": playlists,
        "can_curate": user.get("email", "").casefold() in _admin_emails(),
    }


@router.put("/movies/{movie_id}/progress")
def save_progress(
    movie_id: str,
    payload: ProgressUpdate,
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    if not db.db.kgm_cinema_movies.find_one({"_id": movie_id, "hidden": {"$ne": True}}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="Science film not found")
    duration = float(payload.duration or 0)
    completed = bool(duration > 0 and payload.seconds >= max(duration * 0.9, duration - 30))
    db.db.kgm_cinema_progress.update_one(
        {"user_id": user["_id"], "movie_id": movie_id},
        {"$set": {"seconds": float(payload.seconds), "duration": duration, "completed": completed, "updated_at": _now()}},
        upsert=True,
    )
    return {"ok": True, "completed": completed}


@router.post("/movies/{movie_id}/like")
def toggle_like(movie_id: str, user: dict[str, Any] = Depends(_require_chat_user), db: Database = Depends(get_database)) -> dict[str, Any]:
    _ensure_indexes(db)
    if not db.db.kgm_cinema_movies.find_one({"_id": movie_id, "hidden": {"$ne": True}}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="Science film not found")
    query = {"user_id": user["_id"], "movie_id": movie_id}
    existing = db.db.kgm_cinema_likes.find_one(query)
    if existing:
        db.db.kgm_cinema_likes.delete_one({"_id": existing["_id"]})
        db.db.kgm_cinema_movies.update_one({"_id": movie_id}, {"$inc": {"like_count": -1}})
        liked = False
    else:
        try:
            db.db.kgm_cinema_likes.insert_one({**query, "created_at": _now()})
            db.db.kgm_cinema_movies.update_one({"_id": movie_id}, {"$inc": {"like_count": 1}})
        except DuplicateKeyError:
            pass
        liked = True
    movie = db.db.kgm_cinema_movies.find_one({"_id": movie_id}, {"like_count": 1}) or {}
    return {"liked": liked, "like_count": max(0, int(movie.get("like_count", 0)))}


@router.post("/playlists")
def create_playlist(payload: PlaylistCreate, user: dict[str, Any] = Depends(_require_chat_user), db: Database = Depends(get_database)) -> dict[str, Any]:
    _ensure_indexes(db)
    name = re.sub(r"\s+", " ", payload.name).strip()
    item = {"user_id": user["_id"], "name": name, "movie_ids": [], "created_at": _now(), "updated_at": _now()}
    result = db.db.kgm_cinema_playlists.insert_one(item)
    return {"id": str(result.inserted_id), "name": name, "movie_ids": []}


@router.post("/playlists/{playlist_id}/movies/{movie_id}")
def toggle_playlist_movie(
    playlist_id: str,
    movie_id: str,
    user: dict[str, Any] = Depends(_require_chat_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    if not ObjectId.is_valid(playlist_id):
        raise HTTPException(status_code=404, detail="Playlist not found")
    playlist = db.db.kgm_cinema_playlists.find_one({"_id": ObjectId(playlist_id), "user_id": user["_id"]})
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")
    if not db.db.kgm_cinema_movies.find_one({"_id": movie_id, "hidden": {"$ne": True}}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="Science film not found")
    current = list(playlist.get("movie_ids", []))
    if movie_id in current:
        current = [item for item in current if item != movie_id]
        added = False
    else:
        current.append(movie_id)
        current = current[-200:]
        added = True
    db.db.kgm_cinema_playlists.update_one({"_id": playlist["_id"]}, {"$set": {"movie_ids": current, "updated_at": _now()}})
    return {"added": added, "movie_ids": current}


@router.post("/admin/youtube")
def add_youtube_movie(
    payload: YoutubeMovieCreate,
    admin: dict[str, Any] = Depends(_require_cinema_admin),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    if not payload.stem_confirmed or not payload.embed_confirmed:
        raise HTTPException(status_code=400, detail="Confirm that this is STEM content and that official YouTube embedding is allowed")
    if not payload.youtube_id and not payload.youtube_playlist_id:
        raise HTTPException(status_code=400, detail="Add a YouTube video or playlist ID")
    if payload.youtube_id and not _YOUTUBE_ID_RE.match(payload.youtube_id):
        raise HTTPException(status_code=400, detail="Invalid YouTube video ID")
    if payload.youtube_playlist_id and not _YOUTUBE_ID_RE.match(payload.youtube_playlist_id):
        raise HTTPException(status_code=400, detail="Invalid YouTube playlist ID")
    movie_id = f"yt-{uuid.uuid4().hex[:12]}"
    item = {
        "_id": movie_id,
        "title": payload.title.strip(),
        "description": payload.description.strip(),
        "category": _clean_category(payload.category),
        "source": "youtube_playlist" if payload.youtube_playlist_id and not payload.youtube_id else "youtube",
        "youtube_id": payload.youtube_id,
        "youtube_playlist_id": payload.youtube_playlist_id,
        "channel": payload.channel.strip(),
        "age_rating": payload.age_rating.strip(),
        "duration_label": payload.duration_label.strip(),
        "language": payload.language.strip(),
        "topics": [item.strip()[:50] for item in payload.topics if item.strip()][:8],
        "learn": [item.strip()[:140] for item in payload.learn if item.strip()][:6],
        "attribution": payload.attribution.strip(),
        "source_page": payload.source_page.strip(),
        "download_allowed": False,
        "featured": False,
        "like_count": 0,
        "hidden": False,
        "created_by": admin["_id"],
        "created_at": _now(),
    }
    db.db.kgm_cinema_movies.insert_one(item)
    return _serialize_movie(item)


@router.post("/admin/upload")
async def upload_render_movie(
    title: str = Form(...),
    description: str = Form(...),
    category: str = Form(...),
    age_rating: str = Form("All ages"),
    duration_label: str = Form(""),
    language: str = Form("English"),
    license: str = Form(...),
    attribution: str = Form(""),
    stem_confirmed: bool = Form(...),
    rights_confirmed: bool = Form(...),
    download_allowed: bool = Form(True),
    file: UploadFile = File(...),
    admin: dict[str, Any] = Depends(_require_cinema_admin),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    if not stem_confirmed or not rights_confirmed:
        raise HTTPException(status_code=400, detail="Confirm STEM scope and redistribution rights before uploading")
    license_key = license.strip().casefold()
    if license_key not in _ALLOWED_LICENSES:
        raise HTTPException(status_code=400, detail="Use public-domain, CC BY/SA, NASA media, or explicit permission")
    content_type = (file.content_type or "").split(";")[0].strip().casefold()
    if content_type not in _ALLOWED_VIDEO_TYPES:
        raise HTTPException(status_code=415, detail="Science Cinema currently accepts MP4 or WebM movies")

    storage = _storage_dir()
    storage.mkdir(parents=True, exist_ok=True)
    extension = _ALLOWED_VIDEO_TYPES[content_type]
    movie_id = f"kgm-{uuid.uuid4().hex[:12]}"
    stored_name = f"{movie_id}{extension}"
    target = storage / stored_name
    max_bytes = int(os.getenv("KGM_CINEMA_MAX_BYTES", str(1024 * 1024 * 1024)))
    size = 0
    first = b""
    try:
        with target.open("wb") as handle:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                if not first:
                    first = chunk[:32]
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(status_code=413, detail="Movie exceeds the configured KGM Science Cinema upload limit")
                handle.write(chunk)
    except Exception:
        if target.exists():
            target.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    valid_signature = (content_type == "video/mp4" and b"ftyp" in first[:24]) or (content_type == "video/webm" and first.startswith(b"\x1aE\xdf\xa3"))
    if not valid_signature:
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=415, detail="File contents do not match the declared video format")

    item = {
        "_id": movie_id,
        "title": title.strip()[:120],
        "description": description.strip()[:800],
        "category": _clean_category(category),
        "source": "render",
        "channel": "KGM Science Cinema",
        "age_rating": age_rating.strip()[:20],
        "duration_label": duration_label.strip()[:40],
        "language": language.strip()[:40],
        "topics": [],
        "learn": [],
        "attribution": attribution.strip()[:160],
        "license": license_key,
        "download_allowed": bool(download_allowed),
        "content_type": content_type,
        "filename": file.filename or stored_name,
        "stored_name": stored_name,
        "size": size,
        "featured": False,
        "like_count": 0,
        "hidden": False,
        "created_by": admin["_id"],
        "created_at": _now(),
    }
    db.db.kgm_cinema_movies.insert_one(item)
    return _serialize_movie(item)


def _file_chunks(path: Path, start: int, length: int, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
    remaining = length
    with path.open("rb") as handle:
        handle.seek(start)
        while remaining > 0:
            chunk = handle.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


@router.get("/movies/{movie_id}/stream")
def stream_render_movie(
    movie_id: str,
    request: Request,
    download: int = Query(default=0, ge=0, le=1),
    db: Database = Depends(get_database),
):
    _ensure_indexes(db)
    movie = db.db.kgm_cinema_movies.find_one({"_id": movie_id, "source": "render", "hidden": {"$ne": True}})
    if not movie:
        raise HTTPException(status_code=404, detail="KGM-hosted science film not found")
    path = _storage_dir() / movie.get("stored_name", "")
    if not path.is_file():
        raise HTTPException(status_code=503, detail="Movie file is not available on the Render cinema disk")
    total = path.stat().st_size
    content_type = movie.get("content_type") or mimetypes.guess_type(path.name)[0] or "video/mp4"
    start, end = 0, total - 1
    status_code = 200
    range_header = request.headers.get("range", "")
    if range_header.startswith("bytes="):
        try:
            raw = range_header.removeprefix("bytes=").split(",", 1)[0]
            left, right = raw.split("-", 1)
            if left:
                start = max(0, int(left))
            if right:
                end = min(total - 1, int(right))
            else:
                end = total - 1
            if start > end or start >= total:
                raise ValueError
            status_code = 206
        except ValueError:
            raise HTTPException(status_code=416, detail="Invalid byte range")
    length = end - start + 1
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", movie.get("filename") or path.name).strip("_") or path.name
    disposition = "attachment" if download and movie.get("download_allowed") else "inline"
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
        "Content-Disposition": f"{disposition}; filename=\"{safe_name}\"; filename*=UTF-8''{quote(movie.get('filename') or safe_name)}",
        "Cache-Control": "public, max-age=3600",
    }
    if status_code == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{total}"
    return StreamingResponse(_file_chunks(path, start, length), status_code=status_code, media_type=content_type, headers=headers)


@router.delete("/admin/movies/{movie_id}")
def delete_movie(
    movie_id: str,
    admin: dict[str, Any] = Depends(_require_cinema_admin),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    _ensure_indexes(db)
    movie = db.db.kgm_cinema_movies.find_one({"_id": movie_id})
    if not movie:
        raise HTTPException(status_code=404, detail="Science film not found")
    if movie.get("source") == "render" and movie.get("stored_name"):
        (_storage_dir() / movie["stored_name"]).unlink(missing_ok=True)
    db.db.kgm_cinema_movies.delete_one({"_id": movie_id})
    db.db.kgm_cinema_likes.delete_many({"movie_id": movie_id})
    db.db.kgm_cinema_progress.delete_many({"movie_id": movie_id})
    db.db.kgm_cinema_playlists.update_many({}, {"$pull": {"movie_ids": movie_id}})
    return {"ok": True}
