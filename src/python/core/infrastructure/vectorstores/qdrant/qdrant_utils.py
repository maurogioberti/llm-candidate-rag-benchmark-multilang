from .qdrant_rest import QdrantREST

DEFAULT_SIZE = 384
DEFAULT_DISTANCE = "Cosine"


def index_documents_with_qdrant(
    docs: list,
    emb,
    qdrant: QdrantREST,
    collection: str,
    size: int = DEFAULT_SIZE,
    distance: str = DEFAULT_DISTANCE,
) -> int:
    qdrant.recreate_collection(collection, size=size, distance=distance)

    if not docs:
        return 0

    vectors = emb.embed_documents([doc.page_content for doc in docs])
    items = [
        (str(index), vectors[index], doc.page_content, doc.metadata)
        for index, doc in enumerate(docs)
    ]

    qdrant.upsert_points(collection, items)
    return qdrant.count(collection)
