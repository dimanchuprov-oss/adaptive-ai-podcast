import asyncio

from app.ai.providers.stub import StubLLMProvider
from app.ai.rag.service import _relevant_excerpt


def test_relevant_excerpt_returns_matching_sentence_not_whole_document():
    document = (
        "Здравствуйте! Мы измерили шум нашего сканера — до 0,4 миллиметра. "
        "Зимой проведем пилот на реальных образцах. Весной ускорим алгоритм."
    )

    score, excerpt = _relevant_excerpt("Какой шум измерили у сканера?", document)

    assert score > 0
    assert excerpt == "Мы измерили шум нашего сканера — до 0,4 миллиметра."
    assert "Зимой проведем пилот" not in excerpt


def test_relevant_excerpt_matches_project_title_with_markdown_heading():
    document = (
        "Наш проект — программно-аппаратный комплекс для автоматического контроля "
        "качества и отбраковки мелких изделий по 3D-сканам. "
        "Зимой проведем пилот на реальных образцах."
    )

    score, excerpt = _relevant_excerpt(
        "### Программно-аппаратный комплекс для автоматического контроля качества "
        "и отбраковки мелких изделий по 3D-сканам.?",
        document,
    )

    assert score > 0
    assert excerpt.startswith("Наш проект")
    assert "Зимой проведем пилот" not in excerpt


def test_stub_answers_with_only_the_retrieved_excerpt():
    excerpt = "Мы измерили шум нашего сканера — до 0,4 миллиметра."

    turn = asyncio.run(StubLLMProvider().generate(
        prompt="Какой шум у сканера?",
        context=[{
            "source_id": "document-id",
            "locator": "страница 1",
            "text": excerpt,
        }],
        speaker_id="alexander",
    ))

    assert excerpt in turn.text
    assert "Зимой проведем пилот" not in turn.text
    assert turn.citations == [{"source_id": "document-id", "locator": "страница 1"}]


def test_relevant_excerpt_matches_russian_inflections():
    document = (
        "Алгоритм строит карту высот для процедурной генерации рельефа по графу. "
        "Затем выполняется экспорт сетки."
    )

    score, excerpt = _relevant_excerpt("Расскажи про процедурную генерацию рельефу?", document)

    assert score > 0
    assert excerpt.startswith("Алгоритм строит карту высот")
    assert "экспорт сетки" not in excerpt


def test_relevant_excerpt_rejects_single_common_word_on_offtopic_query():
    document = "Наша математическая модель описывает построение рельефа по графу."

    score, excerpt = _relevant_excerpt(
        "Какая модель смартфона лучше подходит для съёмки ночью?",
        document,
    )

    assert score == 0.0
    assert excerpt == ""
