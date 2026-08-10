"""Mana Koratlagudem live social API.

KGM feature routers are installed when the FastAPI app is created so Village Chat,
the public upload gallery, Science Cinema, and KGM profiles can share the existing
MongoDB/Render backend.
"""

import re

from fastapi import FastAPI

from .kgm_chat import router as kgm_chat_router
from .kgm_uploads import router as kgm_uploads_router
from .kgm_profiles import router as kgm_profiles_router
from . import kgm_cinema as _kgm_cinema


# Keep Cinema IDs permissive enough for normal YouTube playlist IDs and seed the
# catalog without trying to update MongoDB's immutable _id field.
_kgm_cinema._YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")


def _ensure_cinema_indexes(db):  # type: ignore[no-untyped-def]
    key = id(db.db)
    if key in _kgm_cinema._indexed_databases:
        return
    db.db.kgm_cinema_movies.create_index([("hidden", 1), ("featured", -1), ("created_at", -1)])
    db.db.kgm_cinema_movies.create_index([("category", 1), ("hidden", 1)])
    db.db.kgm_cinema_likes.create_index([("user_id", 1), ("movie_id", 1)], unique=True)
    db.db.kgm_cinema_progress.create_index([("user_id", 1), ("movie_id", 1)], unique=True)
    db.db.kgm_cinema_playlists.create_index([("user_id", 1), ("updated_at", -1)])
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
        self.include_router(kgm_uploads_router)
        self.include_router(kgm_cinema_router)
        self.include_router(kgm_profiles_router)

    FastAPI.__init__ = _fastapi_init_with_kgm_features  # type: ignore[method-assign]
    FastAPI._kgm_features_installed = True  # type: ignore[attr-defined]
