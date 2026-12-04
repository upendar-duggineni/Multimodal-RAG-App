
from app.config import get_settings
from app.services.mongo import get_collection


MEDIA_TYPES = ("text", "pdf", "image", "audio", "video")
DOCUMENT_TYPES = ("text", "pdf")

# Images can have two vectors: the visual embedding and a text embedding
# of their auto-generated caption (vector_kind == "caption").
CAPTION_KIND = "caption"


def threshold_for(media_type: str | None, vector_kind: str | None = None) -> float:
    """
    Score cutoff for a stored vector (see config.py for tuning notes).

    Text vectors (documents and image captions) use SIMILARITY_THRESHOLD;
    visual/audio/video embeddings use MEDIA_SIMILARITY_THRESHOLD.
    """

    settings = get_settings()
    if vector_kind == CAPTION_KIND or media_type in (None, *DOCUMENT_TYPES):
        return settings.similarity_threshold
    return settings.media_similarity_threshold


def result_key(item: dict) -> tuple:
    """
    Identity used to de-duplicate results: one entry per document chunk,
    but only one entry per image/audio/video file (whichever of its
    vectors scored best).
    """

    if item.get("media_type") in DOCUMENT_TYPES:
        return (item.get("file_id"), item.get("chunk_index", 0))
    return (item.get("file_id"),)


def keep_best(best: dict, items: list[dict]) -> None:
    for item in items:
        key = result_key(item)
        if key not in best or item.get("score", 0) > best[key].get("score", 0):
            best[key] = item


def build_media_filter(
    media_type: str | None = None,
    media_types: tuple[str, ...] | list[str] | None = None,
) -> dict | None:
    """
    Build the $vectorSearch pre-filter for media_type.

    Requires `media_type` to be declared as a "filter" field in the
    Atlas Vector Search index (see scripts/create_vector_index.py).
    """

    if media_types:
        types = list(dict.fromkeys(media_types))
        if len(types) == 1:
            return {"media_type": {"$eq": types[0]}}
        return {"media_type": {"$in": types}}

    if media_type:
        return {"media_type": {"$eq": media_type}}

    return None


def vector_search(
    vector: list[float],
    limit: int = 10,
    media_type: str | None = None,
    min_score: float | None = None,
    media_types: tuple[str, ...] | list[str] | None = None,
) -> list[dict]:
    """
    Raw vector search. With `min_score` every result must reach it;
    otherwise each result must reach the cutoff for its own vector kind.
    """

    settings = get_settings()
    collection = get_collection()

    if min_score is not None:
        floor = min_score
    else:
        floor = min(settings.similarity_threshold, settings.media_similarity_threshold)

    vector_stage = {
        "index": settings.mongodb_vector_index,
        "path": "embedding",
        "queryVector": vector,
        "numCandidates": max(100, limit * 20),
        "limit": limit,
    }

    media_filter = build_media_filter(media_type, media_types)
    if media_filter:
        vector_stage["filter"] = media_filter

    pipeline = [
        {"$vectorSearch": vector_stage},
        {
            "$addFields": {
                "score": {"$meta": "vectorSearchScore"}
            }
        },
        {
            "$match": {
                "score": {"$gte": floor}
            }
        },
        {"$project": {"embedding": 0}},
    ]

    results = list(collection.aggregate(pipeline))

    if min_score is not None:
        return results

    return [
        item for item in results
        if item["score"] >= threshold_for(item.get("media_type"), item.get("vector_kind"))
    ]


def multimodal_vector_search(
    vector: list[float],
    per_type_limit: int = 5,
    total_limit: int = 20,
    media_types: tuple[str, ...] | None = None,
) -> list[dict]:
    """
    Search selected modalities.

    If media_types is None, search all modalities.
    """

    selected_types = media_types or MEDIA_TYPES

    best = {}

    for media_type in selected_types:

        if media_type not in MEDIA_TYPES:
            continue

        # Fetch extra so images with two vectors still yield
        # `per_type_limit` distinct files after de-duplication.
        matches = vector_search(
            vector=vector,
            limit=per_type_limit * 2,
            media_type=media_type,
        )

        per_type = {}
        keep_best(per_type, matches)
        top = sorted(per_type.values(), key=lambda i: i.get("score", 0), reverse=True)
        keep_best(best, top[:per_type_limit])

    return sorted(
        best.values(),
        key=lambda item: item.get("score", 0),
        reverse=True,
    )[:total_limit]


def vector_search_many(
    vectors: list[list[float]],
    limit: int = 10,
    media_type: str | None = None,
    media_types: tuple[str, ...] | list[str] | None = None,
    min_score: float | None = None,
) -> list[dict]:
    """
    Search using multiple query vectors.
    Optionally restrict results to one or more media types, and override
    the per-kind cutoffs with a single `min_score`.
    """

    best = {}

    for vector in vectors:
        keep_best(best, vector_search(
            vector=vector,
            limit=limit,
            media_type=media_type,
            media_types=media_types,
            min_score=min_score,
        ))

    return sorted(
        best.values(),
        key=lambda item: item.get("score", 0),
        reverse=True,
    )[:limit]
