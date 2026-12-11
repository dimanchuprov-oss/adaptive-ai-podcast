from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from docx import Document
from pypdf import PdfReader

from app.db.models import ChunkRow, DocumentRow
from app.db.session import session_factory


@dataclass
class IngestionResult:
    document_id: str
    status: str
    chunks: int = 0


class MaterialIngestion:
    async def ingest(self, course_id: str, document_id: str, path: str) -> IngestionResult:
        source = Path(path)
        suffix = source.suffix.lower()

        if suffix == ".pdf":
            reader = PdfReader(str(source))
            sections = [
                (f"страница {number}", page.extract_text() or "")
                for number, page in enumerate(reader.pages, start=1)
            ]
        elif suffix == ".docx":
            document = Document(str(source))
            sections = [("документ", "\n".join(paragraph.text for paragraph in document.paragraphs))]
        elif suffix in {".txt", ".md"}:
            sections = [("документ", source.read_text(encoding="utf-8"))]
        else:
            async with session_factory() as db:
                row = await db.get(DocumentRow, document_id)
                if row:
                    row.status = "failed"
                    await db.commit()
            return IngestionResult(document_id=document_id, status="failed", chunks=0)

        chunks: list[tuple[str, str]] = []
        for locator, text in sections:
            clean = " ".join(text.split())
            for offset in range(0, len(clean), 1200):
                piece = clean[offset : offset + 1200]
                if piece:
                    chunks.append((locator, piece))

        async with session_factory() as db:
            for locator, text in chunks:
                db.add(ChunkRow(
                    id=str(uuid4()),
                    course_id=course_id,
                    document_id=document_id,
                    text=text,
                    locator=locator,
                ))
            row = await db.get(DocumentRow, document_id)
            if row:
                row.status = "ready"
            await db.commit()

        return IngestionResult(document_id=document_id, status="ready", chunks=len(chunks))
