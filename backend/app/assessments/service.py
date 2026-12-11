class AssessmentService:
    async def next_question(self, course_id: str, block_id: str) -> dict:
        return {
            "id": f"question-{course_id}-{block_id}",
            "text": "Какая ключевая мысль этого блока была для вас наиболее важной?",
            "options": [
                "Изложил(а) понимание своими словами",
                "Нужна повторная иллюстрация",
                "Не понял(а) основной материал",
            ],
        }

    async def submit(self, question_id: str, answer: str) -> dict:
        normalized = answer.strip().casefold()
        understood = normalized not in {"не понял(а) основной материал", "нужна повторная иллюстрация", ""}
        return {
            "question_id": question_id,
            "correct": understood,
            "feedback": "Ответ принят; план можно продолжить." if understood else "Ответ принят; добавляю повторное объяснение.",
        }
