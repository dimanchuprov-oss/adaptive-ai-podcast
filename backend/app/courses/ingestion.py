from dataclasses import dataclass

@dataclass
class IngestionResult:
    document_id: str
    status: str
    chunks: int = 0

class MaterialIngestion:
    async def ingest(self, document_id: str, path: str) -> IngestionResult:
        # TODO: extract PDF/DOCX text, preserve page/section locators, enqueue embeddings.
        return IngestionResult(document_id=document_id, status="processing")
