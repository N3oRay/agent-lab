
from agent.core.state import AgentConfig
from agent.tools.registry import ToolRegistry
from agent.environments.fallout.adapter import register_fallout_tools
from agent.orchestrator import Orchestrator

import logging
from pathlib import Path

# Création du dossier des journaux
Path("logs").mkdir(exist_ok=True)

# Configuration des logs
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            "logs/agent.log",
            encoding="utf-8",
        ),
    ],
)

logger = logging.getLogger("agent")


def main():
    # Configuration de l'agent
    config = AgentConfig(
        url="http://127.0.0.1:8090",
        max_steps=20,
        continu=True,
    )

    # Création du registre des outils
    registry = ToolRegistry()

    # Connexion des outils Fallout
    fallout = register_fallout_tools(
        registry,
        titre="FALLOUT",
        pause=3.0,
    )

    # Création de l'agent autonome
    agent = Orchestrator(config, registry)

    logger.info("Lancement de la mission")

    # Lancement de la mission
    result = agent.run(
        "Explore les environs et découvre de nouveaux lieux."
    )

    logger.info("Mission terminée : %s", result.status)
    logger.info("Rapport final : %s", result.final_report)

    print("Statut :", result.status)
    print("Rapport :", result.final_report)


if __name__ == "__main__":
    main()
