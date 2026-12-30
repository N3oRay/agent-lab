
import logging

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
        previous_action = None
        previous_action_had_no_effect = False

        logger.info("Nouvelle mission : %s", objective)
        logger.info("Nombre maximal d'étapes : %s", self.config.max_steps)

        for step in range(1, self.config.max_steps + 1):
            logger.info("===== Étape %d/%d =====", step, self.config.max_steps)

            try:
                logger.info("Planner : préparation d'une proposition")

                proposal = self.planner.plan(
                    state,
                    self.registry.describe(),
                )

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

                signature = (
                    proposal.tool,
                    repr(sorted(proposal.arguments.items())),
                )

                if signature == previous_action and previous_action_had_no_effect:
                    state.status = "blocked"
                    state.final_report = "Action répétée sans effet : arrêt."
                    logger.warning(
                        "Mission bloquée : répétition de %s sans effet",
                        proposal.tool,
                    )
                    return state

                previous_action = signature

                logger.info("Executor : exécution de %s", proposal.tool)
                result = self.executor.execute(proposal)

                logger.info(
                    "Executor : success=%s error=%r output=%s",
                    result.success,
                    result.error,
                    repr(result.output)[:3000],
                )

                previous_action_had_no_effect = (
                    not result.success
                    or (
                        isinstance(result.output, dict)
                        and result.output.get("effect_observed") is False
                        and result.output.get("movement_candidate", {}).get("movement_confirmed") is False
                    )
                )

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

                evaluation = self.critic.evaluate(
                    objective,
                    proposal,
                    result,
                )

                state.feedback = evaluation.feedback

                logger.info(
                    "Critic : goal_reached=%s feedback=%r",
                    evaluation.goal_reached,
                    evaluation.feedback,
                )

                if evaluation.goal_reached:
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
