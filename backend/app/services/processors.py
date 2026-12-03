import io
import fitz
from PIL import Image
from mutagen import File as MutagenFile
from app.utils.chunking import chunk_words

TEXT_EXT = {".txt"}
PDF_EXT = {".pdf"}
IMAGE_MIME = {"image/png", "image/jpeg", "image/webp"}
AUDIO_MIME = {"audio/mpeg", "audio/wav", "audio/x-wav"}
VIDEO_MIME = {"video/mp4"}


def process_text(filename: str, data: bytes) -> list[str]:
    text = data.decode("utf-8-sig")
    return chunk_words(text)


def process_pdf(data: bytes, max_pages: int) -> list[str]:
    doc = fitz.open(stream=data, filetype="pdf")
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
    import tempfile, os, subprocess, json
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
            capture_output=True, text=True, check=True,
        )
        return float(json.loads(result.stdout)["format"]["duration"])
    except FileNotFoundError as exc:
        raise ValueError("Video duration validation requires ffprobe on the server.") from exc
    finally:
        os.unlink(path)
