
import json
import logging

from agent.base import AgentError, BaseAgent
from agent.core.protocol import Evaluation


logger = logging.getLogger("agent.critic")


class CriticAgent(BaseAgent):
    def evaluate(self, objective, proposal, result):
        system = """
Tu es le contrôleur qualité d'un agent autonome.
Vérifie si le résultat répond à l'objectif à partir des seules preuves observables.
Une action exécutée ou un écran modifié ne prouvent pas, à eux seuls, que l'objectif est atteint.
Ne déclare pas l'objectif atteint sans preuve explicite.
Si l'action a échoué, goal_reached doit obligatoirement être false.
Réponds uniquement avec un objet JSON valide, sans bloc Markdown :
{
  "accepted": true,
  "goal_reached": false,
  "feedback": "commentaire",
  "report": "rapport final"
}
Les champs accepted et goal_reached doivent être des booléens JSON.
Les champs feedback et report doivent être des chaînes de caractères.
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

        for field in ("accepted", "goal_reached"):
            if type(data.get(field)) is not bool:
                raise AgentError(f"Champ {field} invalide : booléen attendu")

        for field in ("feedback", "report"):
            if not isinstance(data.get(field), str):
                raise AgentError(f"Champ {field} invalide : chaîne attendue")

        goal_reached = data["goal_reached"]
        accepted = data["accepted"]
        if not result.success:
            goal_reached = False
            accepted = False

        logger.info(
            "Évaluation : accepted=%s goal_reached=%s",
            accepted,
            goal_reached,
        )

        return Evaluation(
            accepted=accepted,
            goal_reached=goal_reached,
            feedback=data["feedback"],
            report=data["report"],
        )
