from typing import List, Dict, Any, Optional
from langchain_core.documents import Document

PROVIDER_NATIVE = "NATIVE"
DEFAULT_LIMIT = 6


class ChromaVectorStore:
    def __init__(self):
        self._chroma_vectorstore = None

    def get_provider_name(self) -> str:
        return PROVIDER_NATIVE

    def index_documents(self, docs: List[Document]) -> Dict[str, Any]:
        from .chroma_utils import index_documents_with_chroma
        self._chroma_vectorstore = index_documents_with_chroma(docs)

        return {
            "chunks": len(docs),
            "points": self.count(),
            "provider": self.get_provider_name()
        }

    def search(
        self,
        query_embedding: List[float],
        limit: int = DEFAULT_LIMIT,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[tuple[str, Dict[str, Any], float]]:
        if not self._chroma_vectorstore:
            self._ensure_vectorstore()

        results = self._chroma_vectorstore.similarity_search_by_vector_with_relevance_scores(
            embedding=query_embedding, k=limit, filter=filter_metadata
        )

        return [(doc.page_content, doc.metadata, score) for doc, score in results]

    def count(self) -> int:
        if not self._chroma_vectorstore:
            self._ensure_vectorstore()

        return self._chroma_vectorstore._collection.count()

    def _ensure_vectorstore(self):
        from .chroma_utils import load_existing_chroma
        if not self._chroma_vectorstore:
            self._chroma_vectorstore = load_existing_chroma()
