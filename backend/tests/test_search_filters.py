import inspect

from app.routes import file_search, upload
from app.services.search import build_media_filter
from scripts.create_vector_index import index_definition


def test_no_filter_when_no_types():
    assert build_media_filter() is None


def test_single_media_type_uses_eq():
    assert build_media_filter("image") == {"media_type": {"$eq": "image"}}
    assert build_media_filter(media_types=("audio",)) == {"media_type": {"$eq": "audio"}}


def test_multiple_media_types_use_in_and_dedupe():
    assert build_media_filter(media_types=("text", "pdf", "text")) == {
        "media_type": {"$in": ["text", "pdf"]}
    }


def test_document_attachments_search_both_text_and_pdf():
    assert file_search.SEARCH_TYPE_BY_EXT[".txt"] == "document"
    assert file_search.SEARCH_TYPE_BY_EXT[".pdf"] == "document"
    assert set(file_search.DOCUMENT_TYPES) == {"text", "pdf"}


def test_index_declares_media_type_filter():
    fields = index_definition(768)["fields"]
    assert {"type": "filter", "path": "media_type"} in fields
    vector = next(f for f in fields if f["type"] == "vector")
    assert vector["numDimensions"] == 768
    assert vector["similarity"] == "cosine"


def test_blocking_handlers_are_not_async():
    assert not inspect.iscoroutinefunction(upload.upload_file)
    assert not inspect.iscoroutinefunction(file_search.search_by_file)
