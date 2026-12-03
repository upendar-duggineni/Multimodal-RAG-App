from fastapi import APIRouter, HTTPException
from app.services.mongo import list_files

router = APIRouter(prefix="/api/files", tags=["files"])


@router.get("")
def get_files():
    try:
        items = list_files()
        return {"files": [
            {"file_id": str(item["_id"]), "filename": item.get("filename"), "media_type": item.get("media_type"), "url": item.get("source_url"), "created_at": item.get("created_at")}
            for item in items
        ]}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))
