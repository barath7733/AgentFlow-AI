from typing import TypedDict
class AgentState(TypedDict, total=False):
    goal: str
    evidence: str
    plan: list[str]
    sources: list[dict]
    report: str
    feedback: str
    approved: bool
    rounds: int
    score: int
    calls: int
