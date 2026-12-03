from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.services.embeddings import embed_text
from app.services.search import vector_search
from app.services.claude import answer_with_context

router = APIRouter(prefix="/api", tags=["search"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


@router.post("/search")
def search(request: ChatRequest):
    try:
        vector = embed_text(request.message, task_type="RETRIEVAL_QUERY")
        matches = vector_search(vector)
        return {"matches": [
            {"file_id": item.get("file_id"), "filename": item.get("filename"), "media_type": item.get("media_type"), "url": item.get("source_url"), "text": item.get("text"), "score": item.get("score")}
            for item in matches
        ]}
    except Exception as exc:
        raise HTTPException(502, f"Search failed: {exc}")


@router.post("/chat")
def chat(request: ChatRequest):
    try:
        matches = vector_search(embed_text(request.message))
        answer = answer_with_context(request.message, matches)
        return {"answer": answer, "matches": [
            {"file_id": item.get("file_id"), "filename": item.get("filename"), "media_type": item.get("media_type"), "url": item.get("source_url"), "text": item.get("text"), "score": item.get("score")}
            for item in matches
        ]}
    except Exception as exc:
        raise HTTPException(502, f"Chat failed: {exc}")
