
import logging

from agent.core.protocol import Evaluation
from agent.core.state import MissionState
from agent.base import AgentError
from agent.planner import PlannerAgent
from agent.executor import ExecutorAgent
from agent.critic import CriticAgent


logger = logging.getLogger("agent.orchestrator")


class Orchestrator:
    def __init__(self, config, registry):
        self.config = config
        self.registry = registry
        self.planner = PlannerAgent(config)
        self.executor = ExecutorAgent(registry)
        self.critic = CriticAgent(config)

    def run(self, objective):
        state = MissionState(objective=objective)
        sans_effet = set()  # outils écartés jusqu'à la prochaine action utile
        pannes_curseur = 0

        logger.info("Nouvelle mission : %s", objective)
        logger.info("Nombre maximal d'étapes : %s", self.config.max_steps)

        for step in range(1, self.config.max_steps + 1):
            logger.info("===== Étape %d/%d =====", step, self.config.max_steps)

            try:
                logger.info("Planner : préparation d'une proposition")

                disponibles = [
                    t for t in self.registry.describe() if t not in sans_effet
                ]
                if not disponibles:
                    state.status = "blocked"
                    state.final_report = "Toutes les actions sont sans effet : arrêt."
                    logger.warning("Mission bloquée : plus aucune action utile")
                    return state

                proposal = self.planner.plan(state, disponibles)

                logger.info(
                    "Planner : outil=%r arguments=%s",
                    proposal.tool,
                    repr(proposal.arguments),
                )

                if not proposal.tool:
                    state.status = "blocked"
                    state.final_report = "Aucune action proposée."
                    logger.warning("Mission bloquée : aucune action proposée")
                    return state

                if proposal.tool in sans_effet:
                    logger.warning("Outil déjà sans effet : %s remplacé par %s",
                                   proposal.tool, disponibles[0])
                    proposal.tool, proposal.arguments = disponibles[0], {}

                logger.info("Executor : exécution de %s", proposal.tool)
                result = self.executor.execute(proposal)

                logger.info(
                    "Executor : success=%s error=%r output=%s",
                    result.success,
                    result.error,
                    repr(result.output)[:3000],
                )

                inutile = not result.success or (
                    isinstance(result.output, dict)
                    and result.output.get("screen_changed") is False
                )
                # Un curseur introuvable est une panne, pas une direction bouchée.
                if "curseur" in (result.error or ""):
                    pannes_curseur += 1
                    if pannes_curseur >= 3:
                        state.status = "blocked"
                        state.final_report = (
                            "Curseur introuvable trois fois : voir "
                            "data/captures/curseur.png."
                        )
                        logger.warning(state.final_report)
                        return state
                else:
                    pannes_curseur = 0

                if inutile and not pannes_curseur:
                    sans_effet.add(proposal.tool)
                elif (isinstance(result.output, dict)
                        and result.output.get("screen_changed")):
                    sans_effet.clear()

                state.record_action({
                    "tool": proposal.tool,
                    "success": result.success,
                    "error": result.error,
                })

                state.observe({
                    "tool": proposal.tool,
                    "output": str(result.output)[:3000],
                    "success": result.success,
                })

                logger.info("Critic : évaluation du résultat")

                if self.config.continu:
                    # Rien à juger : le modèle ne ferait qu'inventer un avis.
                    evaluation = Evaluation(
                        result.success, False,
                        result.error or f"{proposal.tool} exécuté.",
                    )
                else:
                    evaluation = self.critic.evaluate(
                        objective,
                        proposal,
                        result,
                    )

                # Le petit modèle affirme parfois un progrès inexistant :
                # un fait mesuré prime sur son commentaire.
                state.feedback = (
                    f"{proposal.tool} n'a eu aucun effet : choisis autre chose."
                    if inutile else evaluation.feedback
                )

                logger.info(
                    "Critic : goal_reached=%s feedback=%r",
                    evaluation.goal_reached,
                    evaluation.feedback,
                )

                if evaluation.goal_reached and not self.config.continu:
                    state.status = "completed"
                    state.final_report = evaluation.report
                    logger.info("Mission terminée : %s", evaluation.report)
                    return state

            except AgentError as exc:
                state.status = "error"
                state.final_report = str(exc)
                logger.exception("Erreur de l'agent à l'étape %d", step)
                return state

        state.status = "limit_reached"
        state.final_report = "Limite d'étapes atteinte."

        logger.warning(
            "Mission arrêtée : limite de %d étapes atteinte",
            self.config.max_steps,
        )

        return state
