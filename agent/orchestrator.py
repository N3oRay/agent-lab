
from agent.core.state import MissionState
from agent.base import AgentError
from agent.planner import PlannerAgent
from agent.executor import ExecutorAgent
from agent.critic import CriticAgent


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

        for _ in range(self.config.max_steps):
            try:
                proposal = self.planner.plan(
                    state,
                    self.registry.describe(),
                )

                if not proposal.tool:
                    state.status = "blocked"
                    state.final_report = "Aucune action proposée."
                    return state

                signature = (
                    proposal.tool,
                    repr(sorted(proposal.arguments.items())),
                )

                if signature == previous_action and previous_action_had_no_effect:
                    state.status = "blocked"
                    state.final_report = "Action répétée sans effet : arrêt."
                    return state

                previous_action = signature
                result = self.executor.execute(proposal)

                previous_action_had_no_effect = (
                    not result.success
                    or (
                        isinstance(result.output, dict)
                        and result.output.get("effect_observed") is False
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

                evaluation = self.critic.evaluate(
                    objective,
                    proposal,
                    result,
                )

                state.feedback = evaluation.feedback

                if evaluation.goal_reached:
                    state.status = "completed"
                    state.final_report = evaluation.report
                    return state

            except AgentError as exc:
                state.status = "error"
                state.final_report = str(exc)
                return state

        state.status = "limit_reached"
        state.final_report = "Limite d'étapes atteinte."
        return state
