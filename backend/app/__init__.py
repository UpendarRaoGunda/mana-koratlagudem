"""Mana Koratlagudem live social API.

KGM feature routers are installed when the FastAPI app is created so Village Chat,
the public upload gallery, and Science Cinema can share the existing MongoDB/Render backend.
"""

import re

from bson import ObjectId
from fastapi import FastAPI

from .kgm_chat import router as kgm_chat_router
from .kgm_large_uploads import router as kgm_large_uploads_router
from .kgm_uploads import router as kgm_uploads_router
from . import kgm_cinema as _kgm_cinema
from .kgm_cinema_curated import CURATED_YOUTUBE_MOVIES
from .kgm_cinema_gateway_youtube import LEGACY_GATEWAY_YOUTUBE_MOVIES


# Keep Cinema IDs permissive enough for normal YouTube playlist IDs and seed the
# catalog without trying to update MongoDB's immutable _id field.
_kgm_cinema._YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")

# Keep curated records separate from the core router while making them part of the
# same idempotent seed flow. This lets us expand/audit the catalog without touching
# authentication, likes, playlists, streaming or the ObjectId compatibility fix.
_existing_cinema_seed_ids = {str(item.get("_id")) for item in _kgm_cinema.SEED_MOVIES}
_kgm_cinema.SEED_MOVIES.extend(
    item for item in [*CURATED_YOUTUBE_MOVIES, *LEGACY_GATEWAY_YOUTUBE_MOVIES]
    if str(item.get("_id")) not in _existing_cinema_seed_ids
)


def _migrate_legacy_cinema_object_ids(db):  # type: ignore[no-untyped-def]
    """Normalize legacy ObjectId movie IDs to the string IDs exposed by the API.

    Older curated Science Cinema entries used Mongo ObjectIds. The frontend always
    receives ``str(_id)``, while interaction routes look movies up by that string.
    Without normalizing the stored document, a film can play but Like/My List/
    progress return "Science film not found". This migration is idempotent and
    keeps user interaction references aligned with the public string ID.
    """
    legacy_movies = list(db.db.kgm_cinema_movies.find({"_id": {"$type": "objectId"}}))
    for legacy in legacy_movies:
        old_id = legacy["_id"]
        new_id = str(old_id)
        replacement = dict(legacy)
        replacement["_id"] = new_id

        # Insert the string-keyed copy first so there is never a window where the
        # catalog entry disappears. If it already exists, keep the newer copy.
        db.db.kgm_cinema_movies.update_one(
            {"_id": new_id},
            {"$setOnInsert": {key: value for key, value in replacement.items() if key != "_id"}},
            upsert=True,
        )

        db.db.kgm_cinema_likes.update_many({"movie_id": old_id}, {"$set": {"movie_id": new_id}})
        db.db.kgm_cinema_progress.update_many({"movie_id": old_id}, {"$set": {"movie_id": new_id}})
        db.db.kgm_cinema_playlists.update_many({"movie_ids": old_id}, {"$set": {"movie_ids.$[movie]": new_id}}, array_filters=[{"movie": old_id}])
        db.db.kgm_cinema_movies.delete_one({"_id": old_id})


def _ensure_cinema_indexes(db):  # type: ignore[no-untyped-def]
    key = id(db.db)
    if key in _kgm_cinema._indexed_databases:
        return
    db.db.kgm_cinema_movies.create_index([("hidden", 1), ("featured", -1), ("created_at", -1)])
    db.db.kgm_cinema_movies.create_index([("category", 1), ("hidden", 1)])
    db.db.kgm_cinema_likes.create_index([("user_id", 1), ("movie_id", 1)], unique=True)
    db.db.kgm_cinema_progress.create_index([("user_id", 1), ("movie_id", 1)], unique=True)
    db.db.kgm_cinema_playlists.create_index([("user_id", 1), ("updated_at", -1)])
    _migrate_legacy_cinema_object_ids(db)
    for seed in _kgm_cinema.SEED_MOVIES:
        doc = dict(seed)
        movie_id = doc.pop("_id")
        doc.setdefault("created_at", _kgm_cinema._now())
        db.db.kgm_cinema_movies.update_one({"_id": movie_id}, {"$setOnInsert": doc}, upsert=True)
    _kgm_cinema._indexed_databases.add(key)


_kgm_cinema._ensure_indexes = _ensure_cinema_indexes
kgm_cinema_router = _kgm_cinema.router


if not getattr(FastAPI, "_kgm_features_installed", False):
    _original_fastapi_init = FastAPI.__init__

    def _fastapi_init_with_kgm_features(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        _original_fastapi_init(self, *args, **kwargs)
        self.include_router(kgm_chat_router)
        # Register the streamed large-file POST handler before the legacy gallery
        # router so POST /api/kgm-uploads uses the 500 MB video / 200 MB APK path.
        # GET/PUT/DELETE/report/file routes continue to come from kgm_uploads_router.
        self.include_router(kgm_large_uploads_router)
        self.include_router(kgm_uploads_router)
        self.include_router(kgm_cinema_router)

    FastAPI.__init__ = _fastapi_init_with_kgm_features  # type: ignore[method-assign]
    FastAPI._kgm_features_installed = True  # type: ignore[attr-defined]
