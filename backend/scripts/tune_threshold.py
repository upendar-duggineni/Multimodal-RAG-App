"""
Suggest SIMILARITY_THRESHOLD / MEDIA_SIMILARITY_THRESHOLD from real data.

Runs labelled text queries against the indexed library, prints every
file's score and suggests a cutoff for documents (text/pdf) and media
(image/audio/video) that separates relevant from irrelevant files.

Usage (from backend/):
    python -m scripts.tune_threshold
    python -m scripts.tune_threshold --query "cats=catt" --query "rocket launch="

Query format:  "<query text>=<filename substring>[,<substring>...]"
  - Files whose name contains any substring are labelled RELEVANT.
  - An empty right-hand side ("rocket launch=") means nothing is relevant.

Atlas cosine scores are (1 + cosine) / 2, so 0.5 means "unrelated".
Each query makes one Gemini embedding call.
"""

import argparse
from collections import defaultdict

from app.config import get_settings
from app.services.embeddings import embed_text
from app.services.search import DOCUMENT_TYPES, MEDIA_TYPES, vector_search

DEFAULT_QUERIES = [
    "cats=catt",
    "a cute kitten=catt",
    "horse=horse",
    "sustainable farming practices=sustainable_farming",
    "crop rotation and soil health=sustainable_farming",
    "rocket launch into space=",
    "stock market interest rates=",
    "how to bake sourdough bread=",
]


def parse_query(spec: str) -> tuple[str, list[str]]:
    if "=" not in spec:
        raise argparse.ArgumentTypeError(
            f'Query "{spec}" must look like "text=substring" or "text=".'
        )
    text, labels = spec.rsplit("=", 1)
    return text.strip(), [l.strip().lower() for l in labels.split(",") if l.strip()]


def group_of(item: dict) -> str:
    # Image captions are text vectors and share the document cutoff.
    if item.get("media_type") in DOCUMENT_TYPES or item.get("vector_kind") == "caption":
        return "document"
    return "media"


def best_scores_per_file(vector: list[float], limit: int) -> list[dict]:
    """Best-scoring chunk per file, across every media type, no cutoff."""
    best: dict[str, dict] = {}
    for media_type in MEDIA_TYPES:
        for item in vector_search(vector, limit=limit, media_type=media_type, min_score=0):
            key = item.get("file_id")
            if key not in best or item["score"] > best[key]["score"]:
                best[key] = item
    return sorted(best.values(), key=lambda i: i["score"], reverse=True)


def suggest(relevant: list[float], irrelevant: list[float]) -> tuple[float | None, str]:
    if not relevant and not irrelevant:
        return None, "no files of this kind are indexed"
    if not relevant:
        return round(max(irrelevant) + 0.01, 3), "no relevant examples; cutoff just above the best irrelevant score"
    if not irrelevant:
        return round(min(relevant) - 0.01, 3), "no irrelevant examples; cutoff just below the worst relevant score"

    lo, hi = max(irrelevant), min(relevant)
    if hi > lo:
        return round((lo + hi) / 2, 3), f"clean separation: irrelevant <= {lo:.3f} < {hi:.3f} <= relevant"

    # Overlap: pick the cutoff with the fewest misclassifications.
    candidates = sorted(set(relevant + irrelevant))
    def errors(t):
        return sum(s < t for s in relevant) + sum(s >= t for s in irrelevant)
    best = min(candidates, key=lambda t: (errors(t), -t))
    return round(best, 3), (
        f"OVERLAP: relevant and irrelevant scores mix ({hi:.3f}..{lo:.3f}); "
        f"{errors(best)} misclassified at this cutoff"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--query", action="append", type=parse_query,
                        help='"query text=filename substring[,substring]" (repeatable)')
    parser.add_argument("--limit", type=int, default=50, help="max results per media type")
    args = parser.parse_args()

    queries = args.query or [parse_query(q) for q in DEFAULT_QUERIES]
    settings = get_settings()

    scores = defaultdict(lambda: {"relevant": [], "irrelevant": []})

    for text, labels in queries:
        vector = embed_text(text, task_type="RETRIEVAL_QUERY")
        results = best_scores_per_file(vector, args.limit)
        print(f'\nQuery: "{text}"  (relevant: {", ".join(labels) or "none"})')
        for item in results:
            name = item.get("filename") or "?"
            is_rel = any(label in name.lower() for label in labels)
            kind = "relevant" if is_rel else "irrelevant"
            scores[group_of(item)][kind].append(item["score"])
            via = " (caption)" if item.get("vector_kind") == "caption" else ""
            print(f"  {item['score']:.3f}  {'REL ' if is_rel else '    '} {item['media_type']:<6} {name}{via}")

    print("\n" + "=" * 70)
    settings_by_group = {
        "document": ("SIMILARITY_THRESHOLD", settings.similarity_threshold),
        "media": ("MEDIA_SIMILARITY_THRESHOLD", settings.media_similarity_threshold),
    }
    for group, (env_name, current) in settings_by_group.items():
        rel, irr = scores[group]["relevant"], scores[group]["irrelevant"]
        value, reason = suggest(rel, irr)
        print(f"{group.upper()} ({len(rel)} relevant / {len(irr)} irrelevant scores)")
        print(f"  current  {env_name}={current}")
        if value is None:
            print(f"  suggest  (none) - {reason}")
        else:
            print(f"  suggest  {env_name}={value}  - {reason}")
    print("\nSet the suggested values in backend/.env (and Render), then restart the API.")
    print("Few examples = rough estimate; add more files and queries for a reliable cutoff.")


if __name__ == "__main__":
    main()
