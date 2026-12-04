from pymongo import MongoClient
from pymongo.operations import SearchIndexModel
from app.config import get_settings


def index_definition(dimensions: int) -> dict:
    """
    Atlas Vector Search index definition.

    `media_type` must be declared as a filter field, otherwise the
    `filter` clause used by app.services.search is rejected by Atlas.
    """

    return {
        "fields": [
            {
                "type": "vector",
                "path": "embedding",
                "numDimensions": dimensions,
                "similarity": "cosine",
            },
            {
                "type": "filter",
                "path": "media_type",
            },
        ]
    }


def main():
    settings = get_settings()
    if not settings.mongodb_uri:
        raise SystemExit("Set MONGODB_URI in backend/.env first.")
    client = MongoClient(settings.mongodb_uri)
    collection = client[settings.mongodb_database][settings.mongodb_collection]
    name = settings.mongodb_vector_index
    definition = index_definition(settings.embedding_dimensions)
    try:
        existing = list(collection.list_search_indexes(name))
        if existing:
            collection.update_search_index(name, definition)
            print(f"Updated Atlas Vector Search index: {name}")
        else:
            model = SearchIndexModel(
                definition=definition,
                name=name,
                type="vectorSearch",
            )
            created = collection.create_search_index(model)
            print(f"Created Atlas Vector Search index: {created}")
        print("Wait until the index status is READY in Atlas before searching.")
    except Exception as exc:
        print(f"Could not create/update the index automatically: {exc}")
        print("Create or edit it in Atlas Search manually using this name and definition:")
        print(f"name: {name}")
        print(definition)
    finally:
        client.close()


if __name__ == "__main__":
    main()
