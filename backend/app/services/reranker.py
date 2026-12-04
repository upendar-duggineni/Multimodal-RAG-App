"""
Second-stage reranker.

Vector search (stage 1) is fast but coarse: a horse photo and a cat photo
are both "furry animal photos" and end up with similar scores. Here Claude
looks at the query and each candidate together (it can see images) and
keeps only the candidates that actually match.

- Images and text/PDF chunks are judged by Claude on their content.
- Audio and video cannot be sent to Claude, so they are judged by their
  filename only; an uninformative filename ("recording1.mp3") is kept.
- If the reranker fails for any reason, the vector results are returned
  unchanged so search never breaks.
"""

import base64
import logging

from anthropic import Anthropic
from pydantic import BaseModel

from app.config import get_settings
from app.utils.images import prepare_image_for_claude

logger = logging.getLogger(__name__)

RERANKABLE_TYPES = ("image", "text", "pdf", "audio", "video")
FILENAME_ONLY_TYPES = ("audio", "video")
MAX_TEXT_CHARS = 1500

SYSTEM_PROMPT = (
    "You are the relevance filter for a personal file search engine. "
    "You receive a search query and numbered candidate results (images or "
    "text passages). For each candidate decide whether it genuinely matches "
    "what the query asks for, judging by the candidate's actual content. "
    "For an image, it is relevant only if the requested subject is clearly "
    "shown (a query for cats matches images showing a cat, not other "
    "animals). For a text passage, it is relevant only if it is about the "
    "query's topic or helps answer it. When the query is itself an image, a "
    "candidate is relevant if it shows the same kind of main subject. "
    "Audio and video candidates cannot be played, so only their filename is "
    "given: mark one not relevant only when the filename clearly describes "
    "different content from what the query asks for (a query for cat sounds "
    "does not match 'lion-roar.mp3'); if the filename does not describe the "
    "content (e.g. 'recording1.mp3', 'VID_2024.mp4'), mark it relevant. "
    "Ignore loose associations. Return a judgment for every candidate."
)


class Judgment(BaseModel):
    candidate: int
    relevant: bool


class RerankVerdict(BaseModel):
    judgments: list[Judgment]


def _client() -> Anthropic:
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not configured")
    return Anthropic(api_key=settings.anthropic_api_key, timeout=30.0, max_retries=1)


def _query_blocks(
    query_text: str | None,
    query_image: bytes | None,
    query_image_mime: str | None,
) -> list[dict]:
    if query_image is not None:
        # Attachments can be up to 5 MB; downscale to stay within limits.
        query_image, query_image_mime = prepare_image_for_claude(
            query_image, query_image_mime or "image/jpeg"
        )
        return [
            {"type": "text", "text": "Query image (find results similar to this):"},
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": query_image_mime or "image/jpeg",
                    "data": base64.standard_b64encode(query_image).decode("ascii"),
                },
            },
        ]
    return [{"type": "text", "text": f"Query: {query_text}"}]


def _candidate_blocks(index: int, item: dict) -> list[dict]:
    # Audio/video can't be sent to Claude, so the filename is the only clue.
    if item.get("media_type") in FILENAME_ONLY_TYPES:
        return [{
            "type": "text",
            "text": (
                f"Candidate {index} ({item['media_type']} file, cannot be played; "
                f"filename: {item['filename']})"
            ),
        }]
    # For images and text, filenames are deliberately left out: "catt.jpg"
    # would let the model judge by name instead of by the actual content.
    if item.get("media_type") == "image":
        return [
            {"type": "text", "text": f"Candidate {index} (image):"},
            {"type": "image", "source": {"type": "url", "url": item["source_url"]}},
        ]
    text = (item.get("text") or "")[:MAX_TEXT_CHARS]
    return [{"type": "text", "text": f"Candidate {index} (text passage):\n{text}"}]


def _is_rerankable(item: dict) -> bool:
    media_type = item.get("media_type")
    if media_type == "image":
        return bool(item.get("source_url"))
    if media_type in ("text", "pdf"):
        return bool(item.get("text"))
    if media_type in FILENAME_ONLY_TYPES:
        return bool(item.get("filename"))
    return False


def rerank(
    matches: list[dict],
    query_text: str | None = None,
    query_image: bytes | None = None,
    query_image_mime: str | None = None,
) -> list[dict]:
    """
    Return `matches` with irrelevant images / text chunks removed.

    Order is preserved (vector score order). Anything beyond
    `rerank_max_candidates` passes through untouched.
    """

    settings = get_settings()

    if not settings.rerank_enabled or not matches:
        return matches
    if not query_text and query_image is None:
        return matches

    candidates = [
        item for item in matches if _is_rerankable(item)
    ][: settings.rerank_max_candidates]

    if not candidates:
        return matches

    try:
        # Inside the try: preparing the query image can fail too.
        content = _query_blocks(query_text, query_image, query_image_mime)
        for index, item in enumerate(candidates):
            content.extend(_candidate_blocks(index, item))
        content.append({
            "type": "text",
            "text": f"Judge all {len(candidates)} candidates (0 to {len(candidates) - 1}).",
        })

        response = _client().messages.parse(
            model=settings.rerank_model or settings.anthropic_model,
            max_tokens=4000,
            system=SYSTEM_PROMPT,
            output_config={"effort": "low"},
            output_format=RerankVerdict,
            messages=[{"role": "user", "content": content}],
        )

        if response.stop_reason == "refusal" or response.parsed_output is None:
            raise RuntimeError(f"reranker returned no verdict (stop_reason={response.stop_reason})")

        verdict = {j.candidate: j.relevant for j in response.parsed_output.judgments}

    except Exception as exc:  # never let reranking break search
        logger.warning("Reranker failed, returning vector results unchanged: %s", exc)
        return matches

    # Candidates the model skipped are kept (fail open, per item).
    rejected = {
        id(item)
        for index, item in enumerate(candidates)
        if verdict.get(index) is False
    }

    if rejected:
        logger.info("Reranker removed %d of %d candidates", len(rejected), len(candidates))

    return [item for item in matches if id(item) not in rejected]
