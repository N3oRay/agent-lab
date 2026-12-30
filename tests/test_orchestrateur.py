from agent.core.protocol import ActionProposal, Evaluation
from agent.core.state import AgentConfig
from agent.orchestrator import Orchestrator
from agent.tools.registry import ToolRegistry


def test_ecarte_les_actions_sans_effet():
    appels = []
    registre = ToolRegistry()
    for nom in ("a", "b"):
        registre.register(nom, lambda nom=nom: appels.append(nom) or {"screen_changed": False})
    agent = Orchestrator(AgentConfig(max_steps=5), registre)
    agent.planner.plan = lambda state, outils: ActionProposal(tool="a")  # modèle têtu
    agent.critic.evaluate = lambda *_: Evaluation(True, False, "tout va bien")

    etat = agent.run("explorer")

    assert appels == ["a", "b"]
    assert etat.status == "blocked"
