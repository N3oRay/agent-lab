"""Client minimal pour llama-server (API compatible OpenAI)."""

import json
import time
import urllib.request
from pathlib import Path


def demander(
    url: str,
    messages: list[dict],
    max_tokens: int = 1024,
    schema: dict | None = None
) -> str:

    donnees = {
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": max_tokens
    }

    if schema:
        donnees["response_format"] = {
            "type": "json_object",
            "schema": schema
        }

    # Extraction des messages
    mssys = next(
        (m["content"] for m in messages if m["role"] == "system"),
        ""
    )

    msusr = next(
        (m["content"] for m in messages if m["role"] == "user"),
        ""
    )

    # Préparation du log
    log = {
        "stats": {
            "max_tokens": max_tokens,
            "temperature": 0.2
        },
        "mssys": mssys,
        "msusr": msusr,
        "json": schema,
        "metrics": {},
        "status": "pending"
    }

    debut = time.perf_counter()

    try:
        corps = json.dumps(
            donnees,
            ensure_ascii=False
        ).encode("utf-8")

        requete = urllib.request.Request(
            url.rstrip("/") + "/v1/chat/completions",
            data=corps,
            headers={"Content-Type": "application/json"},
        )

        with urllib.request.urlopen(
            requete,
            timeout=900
        ) as reponse:
            resultat = json.load(reponse)

        contenu = resultat["choices"][0]["message"]["content"]

        log["metrics"] = {
            "latency_ms": round(
                (time.perf_counter() - debut) * 1000
            ),
            "prompt_tokens": resultat.get(
                "usage", {}
            ).get("prompt_tokens"),
            "completion_tokens": resultat.get(
                "usage", {}
            ).get("completion_tokens")
        }

        log["status"] = "success"
        log["response"] = contenu

        return contenu

    except Exception as erreur:
        log["metrics"] = {
            "latency_ms": round(
                (time.perf_counter() - debut) * 1000
            )
        }

        log["status"] = "error"
        log["error"] = str(erreur)

        raise

    finally:
        dossier = Path("logs")
        dossier.mkdir(parents=True, exist_ok=True)

        with open(
            dossier / "llm.jsonl",
            "a",
            encoding="utf-8"
        ) as fichier:
            fichier.write(
                json.dumps(log, ensure_ascii=False) + "\n"
            )
