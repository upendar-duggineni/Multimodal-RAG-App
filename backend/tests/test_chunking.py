from app.utils.chunking import chunk_words


def test_chunking_empty_text():
    assert chunk_words("") == []


def test_chunking_overlap_and_size():
    words = [f"w{i}" for i in range(1100)]
    chunks = chunk_words(" ".join(words), chunk_size=500, overlap=50)
    assert len(chunks[0].split()) == 500
    assert len(chunks[1].split()) == 500
    assert chunks[0].split()[-50:] == chunks[1].split()[:50]
    assert chunks[-1].split()[-1] == "w1099"
