
import json
from agent.agents.base import BaseAgent, AgentError
from agent.core.protocol import ActionProposal


class PlannerAgent(BaseAgent):
    def plan(self, state, available_tools):
        system = """
Tu es le planificateur d'un agent autonome.
Choisis UNE seule action à exécuter.
Utilise exclusivement les outils disponibles.
Réponds uniquement en JSON :
{
  "tool": "nom_outil",
  "arguments": {},
  "rationale": "raison",
  "expected_result": "résultat attendu"
}
"""

        context = {
            "objective": state.objective,
            "step": state.step,
            "observations": state.observations[-5:],
            "feedback": state.feedback,
            "available_tools": available_tools,
        }

        data = self.ask_json(
            system,
            json.dumps(context, ensure_ascii=False),
        )

        tool = data.get("tool", "")
        arguments = data.get("arguments", {})

        if not isinstance(tool, str) or not isinstance(arguments, dict):
            raise AgentError("Action invalide")

        return ActionProposal(
            tool=tool,
            arguments=arguments,
            rationale=str(data.get("rationale", "")),
            expected_result=str(data.get("expected_result", "")),
        )
