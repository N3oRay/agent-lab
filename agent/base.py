
import json
import logging

from agent.llm import demander


logger = logging.getLogger("agent.base")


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

    def ask_json(self, system, prompt, retries=2):
        """Demande un objet JSON et retente en cas de réponse mal formée."""
        current_prompt = prompt
        last_error = None

        for attempt in range(retries + 1):
            raw = self.ask(system, current_prompt)
            try:
                result = json.loads(raw)
                if not isinstance(result, dict):
                    raise ValueError("Objet JSON attendu")
                return result
            except (ValueError, TypeError) as exc:
                last_error = exc
                logger.warning(
                    "Réponse JSON invalide (tentative %d/%d) : %s",
                    attempt + 1,
                    retries + 1,
                    repr(raw)[:1000],
                )
                if attempt < retries:
                    current_prompt = (
                        prompt
                        + "\n\nLa réponse précédente n'était pas un JSON valide. "
                        + "Réponds à nouveau avec un unique objet JSON valide, "
                        + "sans commentaire ni bloc Markdown.\n"
                        + "Réponse précédente (à corriger) :\n"
                        + str(raw)[:3000]
                    )

        raise AgentError("Réponse JSON invalide après plusieurs tentatives") from last_error
