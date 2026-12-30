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


def test_une_exploration_ne_s_arrete_pas_sur_l_avis_du_modele():
    registre = ToolRegistry()
    registre.register("a", lambda: {"screen_changed": True})
    agent = Orchestrator(AgentConfig(max_steps=3, continu=True), registre)
    agent.planner.plan = lambda state, outils: ActionProposal(tool="a")
    agent.critic.evaluate = lambda *_: Evaluation(True, True, "objectif atteint")

    etat = agent.run("explorer")

    assert etat.status == "limit_reached"
    assert etat.step == 3


def test_une_destination_bloquee_est_ecartee_sans_arreter_la_mission():
    def bloquee():
        raise RuntimeError("Destination inaccessible.")

    registre = ToolRegistry()
    registre.register("a", bloquee)
    registre.register("b", lambda: {"screen_changed": True})
    agent = Orchestrator(AgentConfig(max_steps=6, continu=True), registre)
    agent.planner.plan = lambda state, outils: ActionProposal(tool=outils[0])
    agent.critic.evaluate = lambda *_: 1 / 0  # ne doit pas être appelé

    etat = agent.run("explorer")

    assert etat.status == "limit_reached"
