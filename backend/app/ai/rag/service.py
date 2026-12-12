import re
from collections import Counter

from sqlalchemy import select

from app.db.models import ChunkRow
from app.db.session import session_factory

STOP_WORDS = {
    "а", "без", "бы", "в", "во", "вот", "для", "до", "же", "за", "и", "из",
    "или", "как", "к", "ко", "ли", "на", "над", "не", "ни", "о", "об", "от",
    "по", "под", "при", "с", "со", "то", "у", "что", "это", "этот", "эта",
    "эти", "мне", "мы", "вы", "он", "она", "они", "какой", "какая", "какие",
    "какое", "почему", "зачем", "где", "когда", "сколько",
}


def _tokens(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]+|\d+(?:[,.]\d+)?", text.casefold(), flags=re.UNICODE)


def _relevant_excerpt(query: str, text: str, max_chars: int = 360) -> tuple[float, str]:
    query_terms = {
        term for term in _tokens(query)
        if term not in STOP_WORDS and (len(term) > 2 or term[0].isdigit())
    }
    if not query_terms:
        return 0.0, ""

    sentences = re.split(r"(?<=[.!?])\s+|(?<=[;])\s+", text.strip())
    best_score = 0.0
    best_sentence = ""
    for sentence in sentences:
        words = _tokens(sentence)
        word_counts = Counter(words)
        matched = sum(min(word_counts[term], 2) for term in query_terms)
        if not matched:
            continue
        score = matched / (len(words) ** 0.5)
        if score > best_score:
            best_score = score
            best_sentence = sentence.strip()

    if len(best_sentence) <= max_chars:
        return best_score, best_sentence

    match_positions = [
        match.start()
        for term in query_terms
        for match in re.finditer(rf"(?<!\w){re.escape(term)}(?!\w)", best_sentence, re.IGNORECASE)
    ]
    if not match_positions:
        return best_score, best_sentence[:max_chars].rsplit(" ", 1)[0] + "…"

    center = min(match_positions)
    start = max(0, center - max_chars // 3)
    end = min(len(best_sentence), start + max_chars)
    excerpt = best_sentence[start:end]
    if start:
        excerpt = "…" + excerpt.lstrip()
    if end < len(best_sentence):
        excerpt = excerpt.rstrip() + "…"
    return best_score, excerpt


class RAGService:
    async def retrieve(self, course_id: str, query: str, limit: int = 5) -> list[dict]:
        async with session_factory() as db:
            result = await db.execute(select(ChunkRow).where(ChunkRow.course_id == course_id))
            chunks = result.scalars().all()

        ranked: list[tuple[float, ChunkRow, str]] = []
        for chunk in chunks:
            score, excerpt = _relevant_excerpt(query, chunk.text)
            if score > 0:
                ranked.append((score, chunk, excerpt))

        ranked.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "source_id": chunk.document_id,
                "locator": chunk.locator,
                "text": excerpt,
                "score": score,
            }
            for score, chunk, excerpt in ranked[: min(limit, 3)]
        ]
