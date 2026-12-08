from typing import Protocol, List, Dict, Any, Optional


class VectorStore(Protocol):
    def search(
        self,
        query_embedding: List[float],
        limit: int = 6,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[tuple[str, Dict[str, Any], float]]:
        ...

    def count(self) -> int:
        ...
