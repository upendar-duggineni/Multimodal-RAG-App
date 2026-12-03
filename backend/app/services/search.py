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


def vector_search_many(vectors: list[list[float]], limit: int = 10) -> list[dict]:
    best = {}
    for vector in vectors:
        for item in vector_search(vector, limit=limit):
            key = (item.get("file_id"), item.get("chunk_index", 0))
            if key not in best or item.get("score", 0) > best[key].get("score", 0):
                best[key] = item
    return sorted(best.values(), key=lambda item: item.get("score", 0), reverse=True)[:limit]
