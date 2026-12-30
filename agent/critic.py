
import json
from agent.agents.base import BaseAgent
from agent.core.protocol import Evaluation


class CriticAgent(BaseAgent):
    def evaluate(self, objective, proposal, result):
        system = """
Tu es le contrôleur qualité d'un agent autonome.
Vérifie si le résultat répond à l'objectif.
Ne déclare pas l'objectif atteint sans preuve.
Réponds uniquement en JSON :
{
  "accepted": true,
  "goal_reached": false,
  "feedback": "commentaire",
  "report": "rapport final"
}
"""

        context = {
            "objective": objective,
            "action": proposal.tool,
            "arguments": proposal.arguments,
            "expected_result": proposal.expected_result,
            "success": result.success,
            "output": str(result.output)[:3000],
            "error": result.error,
        }

        data = self.ask_json(
            system,
            json.dumps(context, ensure_ascii=False),
        )

        return Evaluation(
            accepted=bool(data.get("accepted", False)),
            goal_reached=bool(data.get("goal_reached", False)),
            feedback=str(data.get("feedback", "")),
            report=str(data.get("report", "")),
        )
