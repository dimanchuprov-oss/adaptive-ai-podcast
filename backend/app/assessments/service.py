class AssessmentService:
    async def next_question(
        self,
        course_id: str,
        block_id: str,
        block_title: str = "",
    ) -> dict:
        topic = f" по блоку «{block_title}»" if block_title else ""
        return {
            "id": f"question-{course_id}-{block_id}",
            "block_id": block_id,
            "text": f"Насколько понятно разобрана ключевая мысль{topic}?",
            "options": [
                "Всё понятно, готов(а) двигаться дальше",
                "Нужна повторная иллюстрация",
                "Не понял(а) основной материал",
            ],
        }

    async def submit(self, question_id: str, answer: str) -> dict:
        normalized = answer.strip().casefold()
        needs_review_phrases = (
            "не понял",
            "повтор",
            "сложно",
            "неясно",
            "затрудня",
        )
        understood = bool(normalized) and not any(
            phrase in normalized for phrase in needs_review_phrases
        )
        return {
            "question_id": question_id,
            "correct": understood,
            "feedback": (
                "Ответ принят; материал усвоен, переходим к следующему блоку."
                if understood
                else "Ответ принят; добавляю блок дополнительного объяснения с другим примером."
            ),
        }
