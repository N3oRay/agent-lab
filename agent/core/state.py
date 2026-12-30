
from dataclasses import dataclass, field
from datetime import datetime, timezone
import uuid


@dataclass
class MissionState:
    objective: str
    mission_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: str = "running"
    step: int = 0
    observations: list = field(default_factory=list)
    actions: list = field(default_factory=list)
    feedback: str = ""
    final_report: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def observe(self, data):
        self.observations.append(data)

    def record_action(self, data):
        self.actions.append(data)
        self.step += 1


@dataclass
class AgentConfig:
    url: str = "http://127.0.0.1:8090"
    max_steps: int = 10
    max_tokens: int = 1024
    # Mission sans fin vérifiable (explorer) : seul max_steps l'arrête.
    continu: bool = False

