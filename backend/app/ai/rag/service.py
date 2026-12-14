import re
from collections import Counter

from sqlalchemy import select

from app.db.models import ChunkRow, DocumentRow
from app.db.session import session_factory

STOP_WORDS = {
    "а", "без", "бы", "в", "во", "вот", "для", "до", "же", "за", "и", "из",
    "или", "как", "к", "ко", "ли", "на", "над", "не", "ни", "о", "об", "от",
    "по", "под", "при", "про", "с", "со", "то", "у", "что", "это", "этот", "эта",
    "эти", "мне", "мы", "вы", "он", "она", "они", "какой", "какая", "какие",
    "какое", "почему", "зачем", "где", "когда", "сколько", "такое", "расскажи",
    "объясни", "подскажи", "скажи",
}

_RU_ENDINGS = (
    "иями", "ями", "ами", "ией", "ием", "ему", "ому", "его", "ого",
    "ыми", "ими", "ее", "ие", "ые", "ое", "ей", "ий", "ый", "ой",
    "ем", "ом", "ам", "ям", "ах", "ях", "ую", "юю", "ая", "яя",
    "ов", "ев", "ёв", "ей", "ия", "ья", "ие", "ье", "ии",
    "а", "я", "о", "е", "ё", "у", "ю", "ы", "и",
)


def _tokens(text: str) -> list[str]:
    normalized = text.casefold().replace("ё", "е")
    return re.findall(r"[^\W\d_]+|\d+(?:[,.]\d+)?", normalized, flags=re.UNICODE)


def _stem_ru(word: str) -> str:
    if len(word) <= 4 or word[0].isdigit():
        return word
    for ending in _RU_ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[: -len(ending)]
    return word


def _relevant_excerpt(query: str, text: str, max_chars: int = 360) -> tuple[float, str]:
    query_terms = {
        term for term in _tokens(query)
        if term not in STOP_WORDS and (len(term) > 2 or term[0].isdigit())
    }
    if not query_terms:
        return 0.0, ""

    query_stems = {_stem_ru(term): term for term in query_terms}

    sentences = re.split(r"(?<=[.!?])\s+|(?<=[;])\s+", text.strip())
    best_score = 0.0
    best_sentence = ""
    for sentence in sentences:
        words = _tokens(sentence)
        if not words:
            continue
        word_counts = Counter(words)
        stem_counts = Counter(_stem_ru(w) for w in words)

        matched = 0.0
        for stem, orig_term in query_stems.items():
            exact = min(word_counts[orig_term], 2)
            if exact:
                matched += float(exact)
            else:
                stem_hits = min(stem_counts[stem], 2)
                if stem_hits:
                    matched += 0.75 * stem_hits

        if not matched:
            continue
        min_matched = 1.5 if len(query_terms) >= 4 else 0.75
        if matched < min_matched:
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
        for match in re.finditer(rf"(?<!\w){re.escape(_stem_ru(term))}\w*", best_sentence, re.IGNORECASE)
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
    async def retrieve_course_material(self, course_id: str, limit: int = 8) -> list[dict]:
        async with session_factory() as db:
            result = await db.execute(
                select(ChunkRow, DocumentRow.filename)
                .join(DocumentRow, ChunkRow.document_id == DocumentRow.id)
                .where(ChunkRow.course_id == course_id)
                .order_by(DocumentRow.filename, DocumentRow.id, ChunkRow.position, ChunkRow.id)
            )
            rows = result.all()

        if len(rows) > limit:
            step = (len(rows) - 1) / max(limit - 1, 1)
            rows = [rows[round(index * step)] for index in range(limit)]

        return [
            {
                "source_id": chunk.document_id,
                "filename": filename,
                "locator": chunk.locator,
                "text": chunk.text[:360].rstrip() + ("…" if len(chunk.text) > 360 else ""),
                "context_text": chunk.text,
                "score": 1.0,
            }
            for chunk, filename in rows
        ]

    async def retrieve(self, course_id: str, query: str, limit: int = 5) -> list[dict]:
        async with session_factory() as db:
            result = await db.execute(
                select(ChunkRow, DocumentRow.filename)
                .join(DocumentRow, ChunkRow.document_id == DocumentRow.id)
                .where(ChunkRow.course_id == course_id)
            )
            rows = result.all()

        ranked: list[tuple[float, ChunkRow, str, str]] = []
        for chunk, filename in rows:
            score, excerpt = _relevant_excerpt(query, chunk.text)
            if score > 0:
                ranked.append((score, chunk, filename, excerpt))

        ranked.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "source_id": chunk.document_id,
                "filename": filename,
                "locator": chunk.locator,
                "text": excerpt,
                "context_text": chunk.text,
                "score": score,
            }
            for score, chunk, filename, excerpt in ranked[: min(limit, 3)]
        ]
