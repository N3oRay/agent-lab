
from dataclasses import dataclass, field


@dataclass
class ActionProposal:
    tool: str = ""
    arguments: dict = field(default_factory=dict)
    rationale: str = ""
    expected_result: str = ""


@dataclass
class ToolResult:
    success: bool
    output: object = None
    error: str = ""


@dataclass
class Evaluation:
    accepted: bool
    goal_reached: bool
    feedback: str = ""
    report: str = ""
