from sqlalchemy import select
import re

from app.db.models import ChunkRow
from app.db.session import session_factory


class RAGService:
    async def retrieve(self, course_id: str, query: str, limit: int = 5) -> list[dict]:
        async with session_factory() as db:
            result = await db.execute(select(ChunkRow).where(ChunkRow.course_id == course_id))
            chunks = result.scalars().all()

        terms = [
            term.casefold()
            for term in re.findall(r"[^\W\d_]+", query.casefold(), flags=re.UNICODE)
            if len(term) > 2
        ]
        ranked: list[tuple[float, ChunkRow]] = []
        for chunk in chunks:
            text = chunk.text.casefold()
            score = float(sum(text.count(term) for term in terms)) if terms else 0.0
            if score > 0:
                ranked.append((score, chunk))

        ranked.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "source_id": chunk.document_id,
                "locator": chunk.locator,
                "text": chunk.text,
                "score": score,
            }
            for score, chunk in ranked[:limit]
        ]
