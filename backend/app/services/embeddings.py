from google import genai
from google.genai import types
from app.config import get_settings


def _client():
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    return genai.Client(api_key=settings.gemini_api_key)


def embed_text(text: str) -> list[float]:
    settings = get_settings()
    response = _client().models.embed_content(
        model=settings.gemini_embedding_model,
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=settings.embedding_dimensions),
    )
    return list(response.embeddings[0].values)


def embed_media(data: bytes, mime_type: str) -> list[float]:
    settings = get_settings()
    part = types.Part.from_bytes(data=data, mime_type=mime_type)
    response = _client().models.embed_content(
        model=settings.gemini_embedding_model,
        contents=[part],
        config=types.EmbedContentConfig(output_dimensionality=settings.embedding_dimensions),
    )
    return list(response.embeddings[0].values)
