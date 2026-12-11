from dataclasses import dataclass

@dataclass
class UsageRecord:
    provider: str
    operation: str
    tokens: int = 0
    duration_ms: int = 0
    estimated_cost: float = 0.0

from time import monotonic


class UsageGuard:
    def __init__(self, budget: float) -> None:
        self.budget = budget
        self.spent = 0.0
        self.records: list[UsageRecord] = []

    def can_spend(self, amount: float) -> bool:
        return self.spent + amount <= self.budget

    def record(self, record: UsageRecord, cost: float) -> bool:
        if not self.can_spend(cost):
            return False
        self.spent += cost
        self.records.append(record)
        return True
