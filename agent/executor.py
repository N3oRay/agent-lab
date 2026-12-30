
from agent.core.protocol import ToolResult


class ExecutorAgent:
    def __init__(self, registry):
        self.registry = registry

    def execute(self, proposal):
        if not self.registry.contains(proposal.tool):
            return ToolResult(
                False,
                error=f"Outil non autorisé : {proposal.tool}",
            )

        return self.registry.execute(
            proposal.tool,
            proposal.arguments,
        )
