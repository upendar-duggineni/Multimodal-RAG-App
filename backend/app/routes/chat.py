
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.embeddings import embed_text
from app.services.search import multimodal_vector_search
from app.services.claude import answer_with_context
from app.services.reranker import rerank


router = APIRouter(prefix="/api", tags=["search"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


def detect_search_intent(message: str) -> tuple[str, tuple[str, ...]]:
    """
    Detect whether the user explicitly requests a particular
    media type or wants a general knowledge search.
    """

    query = message.lower()

    image_pattern = (
        r"\b(image|images|picture|pictures|photo|photos|"
        r"photograph|photographs|wallpaper|illustration|"
        r"visuals|drawings)\b"
    )

    audio_pattern = (
        r"\b(audio|audios|sound|sounds|music|"
        r"recording|recordings|voice clip|voice clips)\b"
    )

    video_pattern = (
        r"\b(video|videos|clip|clips|footage)\b"
    )

    document_pattern = (
        r"\b(document|documents|pdf|pdfs|"
        r"text file|text files|written file|written files)\b"
    )

    if re.search(image_pattern, query):
        return "image", ("image",)

    if re.search(audio_pattern, query):
        return "audio", ("audio",)

    if re.search(video_pattern, query):
        return "video", ("video",)

    if re.search(document_pattern, query):
        return "document", ("text", "pdf")

    return "general", ("text", "pdf", "image", "audio", "video")


def format_matches(matches: list[dict]) -> list[dict]:
    """Return only fields required by the frontend."""

    return [
        {
            "file_id": item.get("file_id"),
            "filename": item.get("filename"),
            "media_type": item.get("media_type"),
            "url": item.get("source_url"),
            "text": item.get("text"),
            "score": item.get("score"),
            "chunk_index": item.get("chunk_index"),
        }
        for item in matches
    ]


def retrieve_matches(message: str):
    intent, media_types = detect_search_intent(message)

    vector = embed_text(
        message,
        task_type="RETRIEVAL_QUERY",
    )

    # Stage 1: fast, coarse vector search.
    matches = multimodal_vector_search(
        vector,
        media_types=media_types,
    )

    # Stage 2: Claude drops candidates that don't actually match
    # (e.g. a horse photo returned for "cats").
    matches = rerank(matches, query_text=message)

    return intent, matches


@router.post("/search")
def search(request: ChatRequest):
    try:
        intent, matches = retrieve_matches(request.message)

        return {
            "intent": intent,
            "matches": format_matches(matches),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Search failed: {exc}",
        )


@router.post("/chat")
def chat(request: ChatRequest):
    try:
        intent, matches = retrieve_matches(request.message)

        # For explicit media requests, show matching files.
        # Do not ask Claude to generate or describe unavailable media.
        if intent in ("image", "audio", "video"):
            labels = {
                "image": "images",
                "audio": "audio files",
                "video": "videos",
            }

            answer = (
                f"Found {len(matches)} matching {labels[intent]} "
                "in your indexed library."
                if matches
                else f"No matching {labels[intent]} were found in your indexed library."
            )

            return {
                "intent": intent,
                "answer": answer,
                "matches": format_matches(matches),
            }

        # Claude receives only text-based knowledge sources.
        text_matches = [
            item for item in matches
            if item.get("media_type") in ("text", "pdf")
            and item.get("text")
        ]

        answer = answer_with_context(
            request.message,
            text_matches,
        )

        return {
            "intent": intent,
            "answer": answer,
            "matches": format_matches(matches),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Chat failed: {exc}",
        )
