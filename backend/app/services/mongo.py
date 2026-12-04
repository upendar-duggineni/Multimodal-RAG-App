from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pymongo import MongoClient
from app.config import get_settings


@lru_cache
def get_collection():
    settings = get_settings()
    if not settings.mongodb_uri:
        raise RuntimeError("MONGODB_URI is not configured")
    # Generous timeouts: on slow links (e.g. a phone hotspot) the first
    # Atlas connection can take 15-25 s; 8 s made requests fail.
    client = MongoClient(
        settings.mongodb_uri,
        serverSelectionTimeoutMS=30000,
        connectTimeoutMS=20000,
    )
    collection = client[settings.mongodb_database][settings.mongodb_collection]
    collection.create_index("file_id")
    collection.create_index("expires_at", expireAfterSeconds=0)
    return collection


def create_expiry():
    return datetime.now(timezone.utc) + timedelta(days=get_settings().retention_days)


def count_files(media_type: str) -> int:
    collection = get_collection()
    return len(collection.distinct("file_id", {"media_type": media_type}))


def delete_file(file_id: str) -> dict | None:
    """
    Delete every chunk/vector stored for `file_id`.

    Returns {"filename", "s3_key", "deleted_chunks"} or None if not found.
    """
    collection = get_collection()
    first = collection.find_one({"file_id": file_id}, {"filename": 1, "s3_key": 1})
    if first is None:
        return None
    result = collection.delete_many({"file_id": file_id})
    return {
        "filename": first.get("filename"),
        "s3_key": first.get("s3_key"),
        "deleted_chunks": result.deleted_count,
    }


def list_files():
    collection = get_collection()
    pipeline = [
        {"$sort": {"created_at": -1}},
        {"$group": {"_id": "$file_id", "filename": {"$first": "$filename"}, "media_type": {"$first": "$media_type"}, "source_url": {"$first": "$source_url"}, "created_at": {"$first": "$created_at"}, "caption": {"$max": "$caption"}}},
        {"$sort": {"created_at": -1}},
        {"$limit": 200}
    ]
    return list(collection.aggregate(pipeline))
