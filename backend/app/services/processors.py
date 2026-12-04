import io
import pymupdf as fitz
from PIL import Image
from mutagen import File as MutagenFile
from app.utils.chunking import chunk_words

TEXT_EXT = {".txt"}
PDF_EXT = {".pdf"}
IMAGE_MIME = {"image/png", "image/jpeg", "image/webp"}
AUDIO_MIME = {"audio/mpeg", "audio/wav", "audio/x-wav"}
VIDEO_MIME = {"video/mp4"}


def process_text(filename: str, data: bytes) -> list[str]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Text files must be UTF-8 encoded.") from exc
    return chunk_words(text)


def process_pdf(data: bytes, max_pages: int) -> list[str]:
    with fitz.open(stream=data, filetype="pdf") as doc:
        if len(doc) > max_pages:
            raise ValueError(f"PDF has {len(doc)} pages; maximum is {max_pages}.")
        text = "\n".join(page.get_text() for page in doc)
    return chunk_words(text)


def validate_image(data: bytes):
    with Image.open(io.BytesIO(data)) as image:
        image.verify()


def audio_duration(data: bytes) -> float:
    audio = MutagenFile(io.BytesIO(data))
    if audio is None or not getattr(audio, "info", None):
        raise ValueError("Could not read audio duration or format.")
    return float(audio.info.length)


def video_duration(data: bytes) -> float:
    import os
    import tempfile
    import cv2
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    capture = cv2.VideoCapture(path)
    try:
        if not capture.isOpened():
            raise ValueError("Could not read MP4 video metadata.")
        fps = capture.get(cv2.CAP_PROP_FPS)
        frames = capture.get(cv2.CAP_PROP_FRAME_COUNT)
        if not fps or fps <= 0 or frames <= 0:
            raise ValueError("Could not determine video duration.")
        return float(frames / fps)
    finally:
        capture.release()
        os.unlink(path)
