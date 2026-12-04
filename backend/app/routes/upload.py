import uuid
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, File, UploadFile, HTTPException
from app.config import get_settings
from app.services.mongo import get_collection, count_files, create_expiry
from app.services.storage import upload_bytes
from app.services.embeddings import embed_text, embed_media_vectors
from app.services.captions import caption_image
from app.services.processors import process_text, process_pdf, validate_image, audio_duration, video_duration

router = APIRouter(prefix="/api/upload", tags=["upload"])

RULES = {
    ".txt": ("text", "text/plain", "max_text_bytes"),
    ".pdf": ("pdf", "application/pdf", "max_pdf_bytes"),
    ".png": ("image", "image/png", "max_image_bytes"),
    ".jpg": ("image", "image/jpeg", "max_image_bytes"),
    ".jpeg": ("image", "image/jpeg", "max_image_bytes"),
    ".webp": ("image", "image/webp", "max_image_bytes"),
    ".mp3": ("audio", "audio/mpeg", "max_audio_bytes"),
    ".wav": ("audio", "audio/wav", "max_audio_bytes"),
    ".mp4": ("video", "video/mp4", "max_video_bytes"),
}


# Plain `def` (not `async def`): the handler makes blocking calls to
# Gemini, S3 and MongoDB, so FastAPI must run it in its threadpool
# instead of on the event loop.
@router.post("")
def upload_file(file: UploadFile = File(...)):
    settings = get_settings()
    filename = Path(file.filename or "upload").name
    ext = Path(filename).suffix.lower()
    if ext not in RULES:
        raise HTTPException(415, "Unsupported file type.")
    media_type, expected_mime, size_setting = RULES[ext]
    data = file.file.read()
    if not data:
        raise HTTPException(400, "The uploaded file is empty.")
    if len(data) > getattr(settings, size_setting):
        raise HTTPException(413, f"File exceeds the {getattr(settings, size_setting) // (1024*1024)} MB limit.")
    try:
        if media_type == "image":
            validate_image(data)
        if media_type == "pdf":
            chunks = process_pdf(data, settings.max_pdf_pages)
            if not chunks:
                raise ValueError("No extractable text was found in this PDF.")
        elif media_type == "text":
            chunks = process_text(filename, data)
            if not chunks:
                raise ValueError("No readable text was found in this file.")
        else:
            chunks = []
            if media_type == "audio" and audio_duration(data) > settings.max_audio_seconds:
                raise ValueError(f"Audio must be {settings.max_audio_seconds} seconds or shorter.")
            if media_type == "video" and video_duration(data) > settings.max_video_seconds:
                raise ValueError(f"Video must be {settings.max_video_seconds} seconds or shorter.")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(400, f"Could not validate this file: {exc}")

    try:
        collection = get_collection()
        if count_files(media_type) >= settings.max_files_per_type:
            raise HTTPException(409, f"Maximum of {settings.max_files_per_type} {media_type} files reached.")
        file_id = str(uuid.uuid4())
        prefix = settings.s3_user_prefix.strip("/")
        key = f"{prefix}/{file_id}{ext}"

        # Embed before uploading so a Gemini failure does not leave an
        # orphaned object in S3 (upload-only credentials cannot delete it).
        # Each piece: (text, embedding, vector_kind).
        caption = None
        if media_type in {"text", "pdf"}:
            pieces = [(chunk, embed_text(chunk), "text") for chunk in chunks]
        else:
            if media_type == "image":
                caption = caption_image(data, expected_mime)
            media_text = caption or ""
            pieces = [
                (media_text, vector, "visual" if media_type == "image" else media_type)
                for vector in embed_media_vectors(data, expected_mime)
            ]
            # Index the caption as text too, so text queries can match it.
            if caption:
                pieces.append((caption, embed_text(caption), "caption"))
        if not pieces:
            raise RuntimeError("No embeddings were generated for this file.")

        url = upload_bytes(data, key, expected_mime)
        now = datetime.now(timezone.utc)
        base = {
            "file_id": file_id, "filename": filename, "media_type": media_type,
            "source_url": url, "s3_key": key, "created_at": now,
            "expires_at": create_expiry(), "content_type": expected_mime,
            "caption": caption,
        }
        documents = [
            {**base, "chunk_index": index, "text": text, "embedding": vector, "vector_kind": kind}
            for index, (text, vector, kind) in enumerate(pieces)
        ]
        collection.insert_many(documents)
        return {
            "file_id": file_id, "filename": filename, "media_type": media_type,
            "url": url, "chunks_indexed": len(documents), "caption": caption,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, f"Indexing failed: {exc}")
