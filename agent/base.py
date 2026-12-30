
import json
from agent.llm import demander


class AgentError(Exception):
    pass


class BaseAgent:
    def __init__(self, config):
        self.config = config

    def ask(self, system, prompt):
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ]

        try:
            return demander(
                self.config.url,
                messages,
                max_tokens=self.config.max_tokens,
            )
        except Exception as exc:
            raise AgentError(str(exc)) from exc

    def ask_json(self, system, prompt):
        try:
            result = json.loads(self.ask(system, prompt))
        except (ValueError, TypeError) as exc:
            raise AgentError("Réponse JSON invalide") from exc

        if not isinstance(result, dict):
            raise AgentError("Objet JSON attendu")

        return result
