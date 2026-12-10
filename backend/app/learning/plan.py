from dataclasses import dataclass

@dataclass
class LearningPlan:
    version: int
    blocks: list[dict]

class LearningPlanEngine:
    async def create(self, course_id: str) -> LearningPlan:
        return LearningPlan(version=1, blocks=[{"id": "intro", "status": "pending"}])

    async def adapt(self, plan: LearningPlan, signal: dict) -> LearningPlan:
        # TODO: persist reason and produce a new immutable plan version.
        return LearningPlan(version=plan.version + 1, blocks=plan.blocks)
