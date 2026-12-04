from types import SimpleNamespace

import pytest

from app.config import get_settings
from app.services import reranker
from app.services.reranker import Judgment, RerankVerdict, rerank


def _item(name, media_type, score, **extra):
    return {"filename": name, "media_type": media_type, "score": score, **extra}


# URLs use random ids, like the real S3 keys, so filenames never appear in them.
CAT = _item("catt.jpg", "image", 0.71, source_url="https://example.com/1111.jpg")
HORSE = _item("horse.webp", "image", 0.66, source_url="https://example.com/2222.webp")
SONG = _item("song.mp3", "audio", 0.70, source_url="https://example.com/3333.mp3")


class FakeClient:
    def __init__(self, verdict=None, error=None):
        self.verdict, self.error, self.calls = verdict, error, []
        self.messages = SimpleNamespace(parse=self._parse)

    def _parse(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(stop_reason="end_turn", parsed_output=self.verdict)


@pytest.fixture(autouse=True)
def enabled(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "rerank_enabled", True)
    monkeypatch.setattr(settings, "rerank_max_candidates", 12)


def use(monkeypatch, client):
    monkeypatch.setattr(reranker, "_client", lambda: client)
    return client


def test_drops_rejected_images(monkeypatch):
    client = use(monkeypatch, FakeClient(RerankVerdict(judgments=[
        Judgment(candidate=0, relevant=True),
        Judgment(candidate=1, relevant=False),
        Judgment(candidate=2, relevant=True),
    ])))

    result = rerank([CAT, HORSE, SONG], query_text="show me cat images")

    assert result == [CAT, SONG]
    sent = client.calls[0]["messages"][0]["content"]
    image_urls = [b["source"]["url"] for b in sent if b["type"] == "image"]
    assert image_urls == [CAT["source_url"], HORSE["source_url"]]
    # Image filenames must not leak into the prompt.
    assert "catt.jpg" not in str(sent) and "horse.webp" not in str(sent)


def test_audio_is_judged_by_filename(monkeypatch):
    lion = _item("lion-roar.mp3", "audio", 0.82, source_url="https://example.com/4444.mp3")
    client = use(monkeypatch, FakeClient(RerankVerdict(judgments=[
        Judgment(candidate=0, relevant=False),
    ])))

    assert rerank([lion], query_text="give me cat audio") == []
    sent = str(client.calls[0]["messages"][0]["content"])
    assert "lion-roar.mp3" in sent
    # Audio is never sent as an image/URL block.
    assert "4444.mp3" not in sent


def test_failure_returns_vector_results(monkeypatch):
    use(monkeypatch, FakeClient(error=RuntimeError("boom")))
    assert rerank([CAT, HORSE], query_text="cats") == [CAT, HORSE]


def test_missing_judgment_keeps_candidate(monkeypatch):
    use(monkeypatch, FakeClient(RerankVerdict(judgments=[
        Judgment(candidate=1, relevant=False),
    ])))
    assert rerank([CAT, HORSE], query_text="cats") == [CAT]


def test_no_call_when_nothing_rerankable(monkeypatch):
    nameless = {"media_type": "video", "score": 0.7}
    client = use(monkeypatch, FakeClient(RerankVerdict(judgments=[])))
    assert rerank([nameless], query_text="ocean") == [nameless]
    assert client.calls == []


def test_disabled(monkeypatch):
    monkeypatch.setattr(get_settings(), "rerank_enabled", False)
    client = use(monkeypatch, FakeClient(RerankVerdict(judgments=[])))
    assert rerank([CAT, HORSE], query_text="cats") == [CAT, HORSE]
    assert client.calls == []


def _jpeg():
    import io

    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (32, 32), (255, 140, 0)).save(out, format="JPEG")
    return out.getvalue()


def test_undecodable_query_image_falls_back(monkeypatch):
    client = use(monkeypatch, FakeClient(RerankVerdict(judgments=[])))
    assert rerank([CAT, HORSE], query_image=b"not an image") == [CAT, HORSE]
    assert client.calls == []


def test_image_query_is_sent_as_base64(monkeypatch):
    client = use(monkeypatch, FakeClient(RerankVerdict(judgments=[
        Judgment(candidate=0, relevant=True),
        Judgment(candidate=1, relevant=True),
    ])))
    rerank([CAT, HORSE], query_image=_jpeg(), query_image_mime="image/jpeg")
    first_image = next(b for b in client.calls[0]["messages"][0]["content"] if b["type"] == "image")
    assert first_image["source"]["type"] == "base64"
    assert first_image["source"]["media_type"] == "image/jpeg"
