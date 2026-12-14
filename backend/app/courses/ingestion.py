from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import BadZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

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
        return await self.ingest_bytes(
            course_id,
            document_id,
            source.read_bytes(),
            source.suffix.lower(),
        )

    async def ingest_bytes(
        self,
        course_id: str,
        document_id: str,
        content: bytes,
        suffix: str,
    ) -> IngestionResult:
        if suffix not in {".pdf", ".docx", ".txt", ".md"}:
            raise ValueError("Unsupported document format")

        try:
            if suffix == ".pdf":
                reader = PdfReader(BytesIO(content))
                sections = [
                    (f"страница {number}", page.extract_text() or "")
                    for number, page in enumerate(reader.pages, start=1)
                ]
            elif suffix == ".docx":
                document = Document(BytesIO(content))
                sections = [("документ", "\n".join(
                    paragraph.text for paragraph in document.paragraphs
                ))]
            else:
                sections = [("документ", content.decode("utf-8"))]
        except (
            PdfReadError,
            BadZipFile,
            PackageNotFoundError,
            UnicodeDecodeError,
            XMLSyntaxError,
            ValueError,
        ) as exc:
            raise ValueError("Could not parse uploaded document") from exc

        chunks: list[tuple[str, str]] = []
        for locator, text in sections:
            clean = " ".join(text.split())
            for offset in range(0, len(clean), 1200):
                piece = clean[offset : offset + 1200]
                if piece:
                    chunks.append((locator, piece))

        if not chunks:
            raise ValueError("No extractable text found in uploaded document")

        async with session_factory() as db:
            for position, (locator, text) in enumerate(chunks):
                db.add(ChunkRow(
                    id=str(uuid4()),
                    course_id=course_id,
                    document_id=document_id,
                    text=text,
                    locator=locator,
                    position=position,
                ))
            row = await db.get(DocumentRow, document_id)
            if row:
                row.status = "ready"
            await db.commit()

        return IngestionResult(document_id=document_id, status="ready", chunks=len(chunks))
