import io

from PIL import Image

# Claude's recommended maximum edge; larger images are downscaled anyway,
# and big uploads (up to 5 MB) could exceed the per-image request limit.
MAX_EDGE = 1568
PASSTHROUGH_BYTES = 1_000_000


def prepare_image_for_claude(data: bytes, mime: str) -> tuple[bytes, str]:
    """
    Return (bytes, mime) small enough to send to Claude.

    Small images within MAX_EDGE are sent unchanged; anything else is
    downscaled and re-encoded as JPEG.
    """
    with Image.open(io.BytesIO(data)) as image:
        if len(data) <= PASSTHROUGH_BYTES and max(image.size) <= MAX_EDGE:
            return data, mime

        image = image.convert("RGB")
        image.thumbnail((MAX_EDGE, MAX_EDGE))
        out = io.BytesIO()
        image.save(out, format="JPEG", quality=85)
        return out.getvalue(), "image/jpeg"
