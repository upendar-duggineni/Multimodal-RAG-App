from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pymongo import MongoClient
from app.config import get_settings


@lru_cache
def get_collection():
    settings = get_settings()
    if not settings.mongodb_uri:
        raise RuntimeError("MONGODB_URI is not configured")
    client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=8000)
    collection = client[settings.mongodb_database][settings.mongodb_collection]
    collection.create_index("file_id")
    collection.create_index("expires_at", expireAfterSeconds=0)
    return collection


def create_expiry():
    return datetime.now(timezone.utc) + timedelta(days=get_settings().retention_days)


def count_files(media_type: str) -> int:
    collection = get_collection()
    return len(collection.distinct("file_id", {"media_type": media_type}))


def list_files():
    collection = get_collection()
    pipeline = [
        {"$sort": {"created_at": -1}},
        {"$group": {"_id": "$file_id", "filename": {"$first": "$filename"}, "media_type": {"$first": "$media_type"}, "source_url": {"$first": "$source_url"}, "created_at": {"$first": "$created_at"}}},
        {"$sort": {"created_at": -1}},
        {"$limit": 200}
    ]
    return list(collection.aggregate(pipeline))
