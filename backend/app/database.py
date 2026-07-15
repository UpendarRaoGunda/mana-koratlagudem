from __future__ import annotations

from typing import Any

from gridfs import GridFS
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database as MongoDatabase

from .config import get_settings


class Database:
    def __init__(self) -> None:
        settings = get_settings()
        if settings.mongo_mock:
            import mongomock
            from mongomock.gridfs import enable_gridfs_integration

            enable_gridfs_integration()
            self.client = mongomock.MongoClient()
        else:
            if not settings.mongodb_uri:
                raise RuntimeError("MONGODB_URI is required")
            self.client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=8000, connectTimeoutMS=8000)
        self.db: MongoDatabase[Any] = self.client[settings.mongodb_db]
        self.media = GridFS(self.db, collection="media")

    def ensure_indexes(self) -> None:
        self.db.users.create_index("email", unique=True)
        self.db.users.create_index("handle", unique=True)
        self.db.users.create_index([("display_name", ASCENDING), ("handle", ASCENDING)])
        self.db.posts.create_index([("created_at", DESCENDING)])
        self.db.posts.create_index([("author_id", ASCENDING), ("created_at", DESCENDING)])
        self.db.comments.create_index([("post_id", ASCENDING), ("created_at", ASCENDING)])
        self.db.messages.create_index([("participants", ASCENDING), ("created_at", DESCENDING)])
        self.db.notifications.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        self.db.reports.create_index([("reporter_id", ASCENDING), ("created_at", DESCENDING)])

    def ping(self) -> None:
        self.client.admin.command("ping")


_database: Database | None = None


def get_database() -> Database:
    global _database
    if _database is None:
        _database = Database()
    return _database


def reset_database_for_tests() -> None:
    global _database
    _database = None

