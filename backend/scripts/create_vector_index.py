from pymongo import MongoClient
from pymongo.operations import SearchIndexModel
from app.config import get_settings


def main():
    settings = get_settings()
    if not settings.mongodb_uri:
        raise SystemExit("Set MONGODB_URI in backend/.env first.")
    client = MongoClient(settings.mongodb_uri)
    collection = client[settings.mongodb_database][settings.mongodb_collection]
    definition = {
        "fields": [{
            "type": "vector",
            "path": "embedding",
            "numDimensions": settings.embedding_dimensions,
            "similarity": "cosine",
        }]
    }
    try:
        model = SearchIndexModel(
            definition=definition,
            name=settings.mongodb_vector_index,
            type="vectorSearch",
        )
        name = collection.create_search_index(model)
        print(f"Created Atlas Vector Search index: {name}")
    except Exception as exc:
        print(f"Could not create index automatically: {exc}")
        print("Create it in Atlas Search manually using the same name and definition:")
        print(definition)
    finally:
        client.close()


if __name__ == "__main__":
    main()
