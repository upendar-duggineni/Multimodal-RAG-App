from fastapi import APIRouter, HTTPException
from app.services.mongo import list_files, delete_file
from app.services.storage import delete_object

router = APIRouter(prefix="/api/files", tags=["files"])


@router.get("")
def get_files():
    try:
        items = list_files()
        return {"files": [
            {"file_id": str(item["_id"]), "filename": item.get("filename"), "media_type": item.get("media_type"), "url": item.get("source_url"), "created_at": item.get("created_at"), "caption": item.get("caption")}
            for item in items
        ]}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.delete("/{file_id}")
def remove_file(file_id: str):
    """
    Remove a file from the library: all its vectors in MongoDB (so it no
    longer appears in the sidebar or search), then try the S3 original.
    """
    try:
        removed = delete_file(file_id)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Delete failed: {exc}")

    if removed is None:
        raise HTTPException(status_code=404, detail="File not found. It may already be deleted.")

    s3_deleted, s3_message = delete_object(removed["s3_key"])

    return {
        "file_id": file_id,
        "filename": removed["filename"],
        "deleted_chunks": removed["deleted_chunks"],
        "s3_deleted": s3_deleted,
        "s3_message": s3_message,
    }
