from dataclasses import dataclass


@dataclass
class LearningPlan:
    version: int
    blocks: list[dict]


class LearningPlanEngine:
    async def create(self, course_id: str) -> LearningPlan:
        del course_id
        return LearningPlan(
            version=1,
            blocks=[
                {"id": "intro", "title": "Введение и ключевые идеи", "status": "active"},
                {"id": "core", "title": "Основные механизмы и примеры", "status": "pending"},
                {"id": "summary", "title": "Итоги и закрепление", "status": "pending"},
            ],
        )

    async def adapt(self, plan: LearningPlan, signal: dict) -> LearningPlan:
        reason = str(signal.get("reason", "Адаптация по прогрессу слушателя"))
        blocks = [dict(block) for block in plan.blocks]
        for block in blocks:
            block["status"] = block.get("status", "pending")

        active_index = next(
            (idx for idx, block in enumerate(blocks) if block["status"] == "active"),
            None,
        )

        if signal.get("understood") is False:
            if active_index is not None:
                current = blocks[active_index]
                if str(current.get("id", "")).startswith("review"):
                    current["reason"] = reason
                else:
                    current["status"] = "pending"
                    blocks.insert(
                        active_index,
                        {
                            "id": f"review-{plan.version}",
                            "title": "Дополнительное объяснение",
                            "status": "active",
                            "reason": reason,
                        },
                    )
            else:
                blocks.insert(
                    0,
                    {
                        "id": f"review-{plan.version}",
                        "title": "Дополнительное объяснение",
                        "status": "active",
                        "reason": reason,
                    },
                )
        elif signal.get("understood") is True:
            if active_index is not None:
                blocks[active_index]["status"] = "completed"
                start_next = active_index + 1
            else:
                start_next = 0
            for block in blocks[start_next:]:
                if block["status"] in {"pending", "available"}:
                    block["status"] = "active"
                    break

        return LearningPlan(version=plan.version + 1, blocks=blocks)

    @staticmethod
    def active_block(plan: LearningPlan) -> dict:
        for block in plan.blocks:
            if block.get("status") == "active":
                return block
        for block in plan.blocks:
            if block.get("status") in {"pending", "available"}:
                return block
        return plan.blocks[-1] if plan.blocks else {"id": "intro", "title": "Введение", "status": "completed"}

    @staticmethod
    def progress_percent(plan: LearningPlan) -> int:
        if not plan.blocks:
            return 0
        completed = sum(1 for block in plan.blocks if block.get("status") == "completed")
        return round((completed / len(plan.blocks)) * 100)
