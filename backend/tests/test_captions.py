import io

from PIL import Image

from app.config import get_settings
from app.services.search import keep_best, result_key, threshold_for
from app.utils.images import MAX_EDGE, prepare_image_for_claude


def _png(width, height):
    out = io.BytesIO()
    Image.new("RGB", (width, height), (200, 120, 40)).save(out, format="PNG")
    return out.getvalue()


def test_small_image_passes_through_unchanged():
    data = _png(64, 64)
    assert prepare_image_for_claude(data, "image/png") == (data, "image/png")


def test_large_image_is_downscaled_to_jpeg():
    out, mime = prepare_image_for_claude(_png(4000, 3000), "image/png")
    assert mime == "image/jpeg"
    with Image.open(io.BytesIO(out)) as image:
        assert max(image.size) == MAX_EDGE


def test_caption_vectors_use_text_threshold():
    settings = get_settings()
    assert threshold_for("image", "caption") == settings.similarity_threshold
    assert threshold_for("image", "visual") == settings.media_similarity_threshold
    assert threshold_for("image") == settings.media_similarity_threshold
    assert threshold_for("pdf") == settings.similarity_threshold


def test_one_result_per_image_but_per_chunk_for_documents():
    visual = {"file_id": "a", "media_type": "image", "chunk_index": 0, "score": 0.70}
    caption = {"file_id": "a", "media_type": "image", "chunk_index": 1, "score": 0.88}
    chunk0 = {"file_id": "d", "media_type": "pdf", "chunk_index": 0, "score": 0.9}
    chunk1 = {"file_id": "d", "media_type": "pdf", "chunk_index": 1, "score": 0.85}

    assert result_key(visual) == result_key(caption)
    assert result_key(chunk0) != result_key(chunk1)

    best = {}
    keep_best(best, [visual, caption, chunk0, chunk1])
    assert sorted(best.values(), key=lambda i: -i["score"]) == [chunk0, caption, chunk1]
