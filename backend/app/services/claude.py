from anthropic import Anthropic
from app.config import get_settings


def answer_with_context(question: str, matches: list[dict]) -> str:
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not configured")
    snippets = []
    for index, item in enumerate(matches[:8], 1):
        text = item.get("text") or f"[{item.get('media_type', 'file')}: {item.get('filename', 'unnamed')}]"
        snippets.append(f"Source {index} ({item.get('filename', 'unknown')}): {text[:3500]}")
    context = "\n\n".join(snippets) or "No relevant sources were retrieved."
    client = Anthropic(api_key=settings.anthropic_api_key)
    response = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=700,
        system="Answer only from the supplied retrieved context. If it does not contain the answer, say you could not find that information in the indexed files. Do not invent facts. Mention source filenames when useful.",
        messages=[{"role": "user", "content": f"Question: {question}\n\nRetrieved context:\n{context}"}],
    )
    return "".join(block.text for block in response.content if getattr(block, "type", "") == "text")
