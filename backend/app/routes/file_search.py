
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException

from app.config import get_settings
from app.services.embeddings import embed_media_vectors, embed_text
from app.services.processors import (
    process_text,
    process_pdf,
    validate_image,
    audio_duration,
    video_duration,
)
from app.services.search import vector_search_many
from app.services.reranker import rerank

router = APIRouter(prefix="/api/search", tags=["similarity"])


MIME_BY_EXT = {
    ".txt": "text/plain",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".mp4": "video/mp4",
}

# File types that should be searched for each attachment.
# Text and PDF are both written documents, so each finds the other.
DOCUMENT_TYPES = ("text", "pdf")

SEARCH_TYPE_BY_EXT = {
    ".txt": "document",
    ".pdf": "document",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
    ".mp3": "audio",
    ".wav": "audio",
    ".mp4": "video",
}


# Plain `def` (not `async def`): the handler makes blocking calls to
# Gemini and MongoDB, so FastAPI must run it in its threadpool instead
# of on the event loop.
@router.post("/file")
def search_by_file(file: UploadFile = File(...)):
    settings = get_settings()

    # Validate extension.
    name = Path(file.filename or "attachment").name
    ext = Path(name).suffix.lower()

    if ext not in MIME_BY_EXT:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type.",
        )

    # Read attachment.
    data = file.file.read()

    limits = {
        ".txt": settings.max_text_bytes,
        ".pdf": settings.max_pdf_bytes,
        ".png": settings.max_image_bytes,
        ".jpg": settings.max_image_bytes,
        ".jpeg": settings.max_image_bytes,
        ".webp": settings.max_image_bytes,
        ".mp3": settings.max_audio_bytes,
        ".wav": settings.max_audio_bytes,
        ".mp4": settings.max_video_bytes,
    }

    if not data:
        raise HTTPException(
            status_code=400,
            detail="The attached file is empty.",
        )

    if len(data) > limits[ext]:
        raise HTTPException(
            status_code=413,
            detail="Attached file exceeds the allowed size.",
        )

    mime = MIME_BY_EXT[ext]
    search_type = SEARCH_TYPE_BY_EXT[ext]

    # Text used as the reranker query for document attachments.
    combined_text = None

    try:
        # TEXT ATTACHMENT
        if ext == ".txt":
            chunks = process_text(name, data)

            if not chunks:
                raise ValueError("No text found in attachment.")

            combined_text = " ".join(chunks)[:12000]

            vector = embed_text(
                combined_text,
                task_type="RETRIEVAL_QUERY",
            )

            vectors = [vector]

        # PDF ATTACHMENT
        elif ext == ".pdf":
            chunks = process_pdf(
                data,
                settings.max_pdf_pages,
            )

            if not chunks:
                raise ValueError(
                    "No extractable text found in PDF."
                )

            combined_text = " ".join(chunks)[:12000]

            vector = embed_text(
                combined_text,
                task_type="RETRIEVAL_QUERY",
            )

            vectors = [vector]

        # IMAGE ATTACHMENT
        elif mime.startswith("image/"):
            validate_image(data)

            vectors = embed_media_vectors(
                data,
                mime,
            )

        # AUDIO ATTACHMENT
        elif mime.startswith("audio/"):
            duration = audio_duration(data)

            if duration > settings.max_audio_seconds:
                raise ValueError(
                    f"Audio must be {settings.max_audio_seconds} seconds or shorter."
                )

            vectors = embed_media_vectors(
                data,
                mime,
            )

        # VIDEO ATTACHMENT
        elif mime.startswith("video/"):
            duration = video_duration(data)

            if duration > settings.max_video_seconds:
                raise ValueError(
                    f"Video must be {settings.max_video_seconds} seconds or shorter."
                )

            vectors = embed_media_vectors(
                data,
                mime,
            )

        else:
            raise ValueError("Unsupported attachment type.")

        if not vectors:
            raise ValueError(
                "No embeddings were generated for this attachment."
            )

        # Search only the matching modality. TXT and PDF attachments
        # search both document types.
        media_types = (
            DOCUMENT_TYPES
            if search_type == "document"
            else (search_type,)
        )

        # Audio/video are compared file-to-file without a reranker, so they
        # use dedicated (much stricter) same-kind cutoffs.
        same_kind_cutoff = {
            "audio": settings.audio_match_threshold,
            "video": settings.video_match_threshold,
        }.get(search_type)

        matches = vector_search_many(
            vectors,
            limit=20,
            media_types=media_types,
            min_score=same_kind_cutoff,
        )

        # Stage 2: Claude reranks images (query = the attached image) and
        # documents (query = the attachment's text). Audio/video pass through.
        if search_type == "image":
            matches = rerank(matches, query_image=data, query_image_mime=mime)
        elif search_type == "document":
            matches = rerank(matches, query_text=combined_text[:4000])

        formatted_matches = [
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

        return {
            "attachment": name,
            "search_type": search_type,
            "total_matches": len(formatted_matches),
            "matches": formatted_matches,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"File similarity search failed: {exc}",
        )
