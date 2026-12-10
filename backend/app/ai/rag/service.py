class RAGService:
    async def retrieve(self, course_id: str, query: str, limit: int = 5) -> list[dict]:
        # TODO: hybrid full-text + pgvector retrieval filtered by course and ACL.
        return [{"source_id": "stub-source", "locator": "demo", "text": "Stub context", "score": 0.0}]
