import logging
from typing import List, Dict, Any, Optional
from langchain_core.documents import Document

from ...shared.config_loader import get_config

PROVIDER_QDRANT = "QDRANT"
DEFAULT_LIMIT = 6
DOCUMENT_KEY = "document"

logger = logging.getLogger(__name__)


class QdrantVectorStore:
    def __init__(self):
        self._collection = get_config().get_collection_name()

    def get_provider_name(self) -> str:
        return PROVIDER_QDRANT

    def index_documents(self, docs: List[Document]) -> Dict[str, Any]:
        from .qdrant_rest import QdrantREST
        from .qdrant_utils import index_documents_with_qdrant
        from ...embeddings.huggingface.embedding_client import load_embeddings

        qdrant = QdrantREST()
        embeddings = load_embeddings()
        total = index_documents_with_qdrant(docs, embeddings, qdrant, self._collection)
        return {
            "chunks": len(docs),
            "points": total,
            "provider": self.get_provider_name()
        }

    def search(
        self,
        query_embedding: List[float],
        limit: int = DEFAULT_LIMIT,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[tuple[str, Dict[str, Any], float]]:
        from .qdrant_rest import QdrantREST

        qdrant = QdrantREST()

        results = qdrant.search(
            collection=self._collection,
            query_vector=query_embedding,
            limit=limit,
            qfilter=filter_metadata
        )

        formatted_results = []
        for idx, result in enumerate(results):
            payload = result.get("payload", {})
            content = payload.get(DOCUMENT_KEY, "")
            metadata = {k: v for k, v in payload.items() if k != DOCUMENT_KEY}
            score = result.get("score", 0.0)

            # Diagnostic logging for benchmarking
            if idx < 3:  # Log top 3 results
                logger.info(f"[PYTHON_RETRIEVAL_{idx}] CandidateID: {metadata.get('candidate_id', 'N/A')}, Section: {metadata.get('type', 'N/A')}, Score: {score:.4f}, Content: \"{content[:100]}...\"")

            formatted_results.append((content, metadata, score))

        if formatted_results:
            logger.info(f"[PYTHON_CONTEXT] Total chunks retrieved: {len(formatted_results)}, Avg score: {sum(r[2] for r in formatted_results) / len(formatted_results):.4f}")

        return formatted_results

    def count(self) -> int:
        from .qdrant_rest import QdrantREST
        return QdrantREST().count(self._collection)
