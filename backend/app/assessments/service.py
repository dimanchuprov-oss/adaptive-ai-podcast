class AssessmentService:
    async def next_question(self, course_id: str, block_id: str) -> dict:
        # TODO: load author-defined questions grounded in course material.
        return {"id": "stub-question", "text": "Что было главным в этом блоке?", "options": []}

    async def submit(self, question_id: str, answer: str) -> dict:
        return {"question_id": question_id, "correct": None, "feedback": "TODO"}
