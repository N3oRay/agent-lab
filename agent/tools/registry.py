
from agent.core.protocol import ToolResult


class ToolRegistry:
    def __init__(self):
        self._tools = {}

    def register(self, name, handler):
        if not name or not callable(handler):
            raise ValueError("Outil invalide")
        if name in self._tools:
            raise ValueError(f"Outil déjà enregistré : {name}")
        self._tools[name] = handler

    def contains(self, name):
        return name in self._tools

    def describe(self):
        return sorted(self._tools.keys())

    def execute(self, name, arguments):
        handler = self._tools.get(name)

        if handler is None:
            return ToolResult(False, error=f"Outil inconnu : {name}")

        try:
            return ToolResult(True, output=handler(**arguments))
        except Exception as exc:
            return ToolResult(False, error=str(exc))

