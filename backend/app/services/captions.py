"""
Automatic image captions.

At upload time Claude describes each image in one or two sentences. The
caption is shown in the UI and indexed as a text vector, so text queries
("orange cat on a sofa") can match it directly, in addition to the image's
own visual embedding.
"""

import base64
import logging

from anthropic import Anthropic

from app.config import get_settings
from app.utils.images import prepare_image_for_claude

logger = logging.getLogger(__name__)

MAX_CAPTION_CHARS = 400

CAPTION_PROMPT = (
    "Write a caption for this image to be used for search. In one or two "
    "plain sentences, state the main subject specifically (for animals, the "
    "species; for people, what they are doing, without guessing identity), "
    "notable colours, the setting, and any clearly readable text. Describe "
    "only what is visible. Reply with the caption only."
)


def caption_image(data: bytes, mime: str) -> str | None:
    """Return a short caption, or None if captioning is off or fails."""

    settings = get_settings()

    if not settings.auto_caption_images or not settings.anthropic_api_key:
        return None

    try:
        image_bytes, image_mime = prepare_image_for_claude(data, mime)
        client = Anthropic(
            api_key=settings.anthropic_api_key, timeout=30.0, max_retries=1
        )
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=2000,
            output_config={"effort": "low"},
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": image_mime,
                            "data": base64.standard_b64encode(image_bytes).decode("ascii"),
                        },
                    },
                    {"type": "text", "text": CAPTION_PROMPT},
                ],
            }],
        )

        if response.stop_reason == "refusal":
            logger.warning("Captioning declined (stop_reason=refusal)")
            return None

        caption = " ".join(
            block.text for block in response.content if block.type == "text"
        ).strip()
        return caption[:MAX_CAPTION_CHARS] or None

    except Exception as exc:  # captions are optional; never fail an upload
        logger.warning("Image captioning failed: %s", exc)
        return None
