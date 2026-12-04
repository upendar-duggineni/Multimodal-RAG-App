"""
Caption images that were uploaded before automatic captions existed.

For every image without a caption: download it from S3, ask Claude for a
caption, store it on the image's records and add a caption text vector.

Usage (from backend/):
    python -m scripts.caption_existing            # caption all uncaptioned images
    python -m scripts.caption_existing --dry-run  # list them only
"""

import argparse
import mimetypes
import urllib.request

from app.services.captions import caption_image
from app.services.embeddings import embed_text
from app.services.mongo import get_collection


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="list uncaptioned images without changing anything")
    args = parser.parse_args()

    collection = get_collection()
    file_ids = collection.distinct("file_id", {"media_type": "image"})
    todo = [
        fid for fid in file_ids
        if not collection.find_one({"file_id": fid, "caption": {"$nin": [None, ""]}})
    ]

    print(f"{len(file_ids)} images indexed, {len(todo)} without a caption.")
    done = failed = 0

    for fid in todo:
        record = collection.find_one({"file_id": fid}, {"embedding": 0})
        name = record.get("filename")
        if args.dry_run:
            print(f"  would caption: {name}")
            continue

        try:
            data = urllib.request.urlopen(record["source_url"], timeout=30).read()
            mime = record.get("content_type") or mimetypes.guess_type(name or "")[0] or "image/jpeg"
            caption = caption_image(data, mime)
            if not caption:
                raise RuntimeError("no caption returned (see warning above)")

            collection.update_many(
                {"file_id": fid},
                {"$set": {"caption": caption, "text": caption}},
            )
            collection.update_many(
                {"file_id": fid, "vector_kind": {"$exists": False}},
                {"$set": {"vector_kind": "visual"}},
            )

            next_index = collection.count_documents({"file_id": fid})
            base = {k: v for k, v in record.items() if k not in ("_id", "embedding")}
            collection.insert_one({
                **base,
                "caption": caption,
                "text": caption,
                "chunk_index": next_index,
                "vector_kind": "caption",
                "embedding": embed_text(caption),
            })
            done += 1
            print(f"  {name}: {caption}")
        except Exception as exc:
            failed += 1
            print(f"  {name}: FAILED - {exc}")

    if not args.dry_run:
        print(f"Captioned {done}, failed {failed}.")


if __name__ == "__main__":
    main()
