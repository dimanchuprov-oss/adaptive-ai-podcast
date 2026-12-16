import re
from collections import Counter
from difflib import SequenceMatcher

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
    # Устные вводные слова и обращения к ведущим не должны завышать порог поиска
    "можно", "пожалуйста", "давай", "еще", "ещё", "чуть", "более", "подробнее",
    "подробно", "опиши", "напомни", "повтори", "можешь", "хочу", "узнать",
    "короче", "слушай", "простыми", "словами", "вообще", "александр",
    "екатерина", "екатерин", "саша", "катя",
}

_RU_ENDINGS = (
    "иями", "ями", "ами", "ией", "ием", "ему", "ому", "его", "ого",
    "ыми", "ими", "иться", "аться", "яться", "ется", "ится", "ются", "ятся",
    "ать", "ять", "еть", "ить", "ыть", "уть", "ешь", "ишь", "ете", "ите",
    "ют", "ут", "ят", "ат", "ет", "ит", "ал", "ил", "ел", "ул",
    "ла", "ло", "ли", "ся", "сь", "ых", "их",
    "ее", "ие", "ые", "ое", "ей", "ий", "ый", "ой",
    "ем", "ом", "ам", "ям", "ах", "ях", "ую", "юю", "ая", "яя",
    "ов", "ев", "ёв", "ия", "ья", "ье", "ии",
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


def _score_words(query_stems: dict[str, str], words: list[str]) -> float:
    if not words:
        return 0.0
    word_counts = Counter(words)
    stem_counts = Counter(_stem_ru(w) for w in words)

    matched = 0.0
    for stem, orig_term in query_stems.items():
        exact = min(word_counts[orig_term], 2)
        if exact:
            matched += float(exact)
            continue
        stem_hits = min(stem_counts[stem], 2)
        if stem_hits:
            matched += 0.75 * stem_hits
            continue
        if len(stem) >= 5 and not stem[0].isdigit():
            best_fuzzy = 0.0
            for candidate_stem in stem_counts:
                if len(candidate_stem) < 5 or abs(len(candidate_stem) - len(stem)) > 2:
                    continue
                if SequenceMatcher(None, stem, candidate_stem).ratio() >= 0.80:
                    best_fuzzy = 0.75
                    break
            matched += best_fuzzy
    return matched


def _truncate_excerpt(best_sentence: str, query_terms: set[str], max_chars: int) -> str:
    if len(best_sentence) <= max_chars:
        return best_sentence

    match_positions = [
        match.start()
        for term in query_terms
        for match in re.finditer(rf"(?<!\w){re.escape(_stem_ru(term))}\w*", best_sentence, re.IGNORECASE)
    ]
    if not match_positions:
        return best_sentence[:max_chars].rsplit(" ", 1)[0] + "…"

    center = min(match_positions)
    start = max(0, center - max_chars // 3)
    end = min(len(best_sentence), start + max_chars)
    excerpt = best_sentence[start:end]
    if start:
        excerpt = "…" + excerpt.lstrip()
    if end < len(best_sentence):
        excerpt = excerpt.rstrip() + "…"
    return excerpt


def _relevant_excerpt(query: str, text: str, max_chars: int = 360) -> tuple[float, str]:
    query_terms = {
        term for term in _tokens(query)
        if term not in STOP_WORDS and (len(term) > 2 or term[0].isdigit())
    }
    if not query_terms:
        return 0.0, ""

    query_stems = {_stem_ru(term): term for term in query_terms}
    min_matched = 1.5 if len(query_terms) >= 4 else 0.75

    sentences = re.split(r"(?<=[.!?])\s+|(?<=[;])\s+", text.strip())
    best_score = 0.0
    best_sentence = ""
    best_any_score = 0.0
    best_any_sentence = ""

    for sentence in sentences:
        words = _tokens(sentence)
        matched = _score_words(query_stems, words)
        if not matched:
            continue
        score = matched / (len(words) ** 0.5)
        if score > best_any_score:
            best_any_score = score
            best_any_sentence = sentence.strip()
        if matched >= min_matched and score > best_score:
            best_score = score
            best_sentence = sentence.strip()

    if best_score > 0:
        return best_score, _truncate_excerpt(best_sentence, query_terms, max_chars)

    # Если термины распределены по соседним предложениям одного чанка, оцениваем чанк целиком.
    chunk_words = _tokens(text)
    chunk_matched = _score_words(query_stems, chunk_words)
    if chunk_matched >= min_matched and best_any_sentence:
        chunk_score = (chunk_matched / max(len(chunk_words), 1) ** 0.5) * 0.7
        return chunk_score, _truncate_excerpt(best_any_sentence, query_terms, max_chars)

    return 0.0, ""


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
