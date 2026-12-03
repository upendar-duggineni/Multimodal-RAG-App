from app.config import get_settings
from app.services.mongo import get_collection


def vector_search(vector: list[float], limit: int = 10) -> list[dict]:
    settings = get_settings()
    collection = get_collection()
    pipeline = [
        {"$vectorSearch": {
            "index": settings.mongodb_vector_index,
            "path": "embedding",
            "queryVector": vector,
            "numCandidates": max(100, limit * 20),
            "limit": limit,
        }},
        {"$addFields": {"score": {"$meta": "vectorSearchScore"}}},
        {"$match": {"score": {"$gte": settings.similarity_threshold}}},
        {"$project": {"embedding": 0}},
    ]
    return list(collection.aggregate(pipeline))
