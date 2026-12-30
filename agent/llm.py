"""Client minimal pour llama-server (API compatible OpenAI)."""
import json
import urllib.request


def demander(url: str, messages: list[dict], max_tokens: int = 1024) -> str:
    corps = json.dumps(
        {"messages": messages, "temperature": 0.2, "max_tokens": max_tokens}
    ).encode()
    requete = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions",
        data=corps,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(requete, timeout=900) as reponse:
        return json.load(reponse)["choices"][0]["message"]["content"]
