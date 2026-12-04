def chunk_words(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks = []
    step = max(1, chunk_size - overlap)
    for start in range(0, len(words), step):
        part = words[start:start + chunk_size]
        if part:
            chunks.append(" ".join(part))
        if start + chunk_size >= len(words):
            break
    return chunks
