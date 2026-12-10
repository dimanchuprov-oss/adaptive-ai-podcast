from dataclasses import dataclass

@dataclass
class UsageRecord:
    provider: str
    operation: str
    tokens: int = 0
    duration_ms: int = 0
    estimated_cost: float = 0.0

class UsageGuard:
    def __init__(self, budget: float) -> None:
        self.budget = budget
        self.spent = 0.0

    def can_spend(self, amount: float) -> bool:
        return self.spent + amount <= self.budget
