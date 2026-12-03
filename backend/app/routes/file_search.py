from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException
from app.config import get_settings
from app.services.embeddings import embed_media_vectors, embed_text
from app.services.processors import process_text, process_pdf, validate_image, audio_duration, video_duration
from app.services.search import vector_search, vector_search_many

router = APIRouter(prefix="/api/search", tags=["similarity"])

MIME_BY_EXT = {
    ".txt": "text/plain", ".pdf": "application/pdf",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".mp3": "audio/mpeg", ".wav": "audio/wav",
    ".mp4": "video/mp4",
}


@router.post("/file")
async def search_by_file(file: UploadFile = File(...)):
    settings = get_settings()
    name = Path(file.filename or "attachment").name
    ext = Path(name).suffix.lower()
    if ext not in MIME_BY_EXT:
        raise HTTPException(415, "Unsupported file type.")
    data = await file.read()
    limits = {
        ".txt": settings.max_text_bytes, ".pdf": settings.max_pdf_bytes,
        ".png": settings.max_image_bytes, ".jpg": settings.max_image_bytes,
        ".jpeg": settings.max_image_bytes, ".webp": settings.max_image_bytes,
        ".mp3": settings.max_audio_bytes, ".wav": settings.max_audio_bytes,
        ".mp4": settings.max_video_bytes,
    }
    if not data:
        raise HTTPException(400, "The attached file is empty.")
    if len(data) > limits[ext]:
        raise HTTPException(413, "Attached file exceeds the allowed size.")
    mime = MIME_BY_EXT[ext]
    try:
        if ext == ".txt":
            chunks = process_text(name, data)
            if not chunks: raise ValueError("No text found in attachment.")
            vector = embed_text(" ".join(chunks)[:12000], task_type="RETRIEVAL_QUERY")
        elif ext == ".pdf":
            chunks = process_pdf(data, settings.max_pdf_pages)
            if not chunks: raise ValueError("No extractable text found in PDF.")
            vector = embed_text(" ".join(chunks)[:12000])
        elif mime.startswith("image/"):
            validate_image(data)
            vectors = embed_media_vectors(data, mime)
        elif mime.startswith("audio/"):
            if audio_duration(data) > settings.max_audio_seconds:
                raise ValueError(f"Audio must be {settings.max_audio_seconds} seconds or shorter.")
            vectors = embed_media_vectors(data, mime)
        else:
            if video_duration(data) > settings.max_video_seconds:
                raise ValueError(f"Video must be {settings.max_video_seconds} seconds or shorter.")
            vectors = embed_media_vectors(data, mime)
        if ext in {".txt", ".pdf"}:
            vectors = [vector]
        matches = vector_search_many(vectors)
        return {"matches": [
            {"file_id": item.get("file_id"), "filename": item.get("filename"), "media_type": item.get("media_type"), "url": item.get("source_url"), "text": item.get("text"), "score": item.get("score"), "chunk_index": item.get("chunk_index")}
            for item in matches
        ]}
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"File similarity search failed: {exc}")
