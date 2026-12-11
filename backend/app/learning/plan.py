from dataclasses import dataclass

@dataclass
class LearningPlan:
    version: int
    blocks: list[dict]

class LearningPlanEngine:
    async def create(self, course_id: str) -> LearningPlan:
        return LearningPlan(version=1, blocks=[{"id": "intro", "status": "pending"}])

    async def adapt(self, plan: LearningPlan, signal: dict) -> LearningPlan:
        reason = signal.get("reason", "Адаптация по прогрессу слушателя")
        blocks = [dict(block) for block in plan.blocks]
        for block in blocks:
            block["status"] = block.get("status", "pending")
        if signal.get("understood") is False:
            blocks.insert(0, {"id": "review", "status": "pending", "reason": reason})
        elif signal.get("understood") is True:
            for block in blocks:
                if block["status"] == "pending":
                    block["status"] = "available"
                    break
        return LearningPlan(version=plan.version + 1, blocks=blocks)
