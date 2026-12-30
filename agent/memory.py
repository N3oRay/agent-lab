"""Journal SQLite des essais."""
import sqlite3
from pathlib import Path


class Memoire:
    def __init__(self, chemin: Path):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(chemin)
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS essais(
                id INTEGER PRIMARY KEY,
                date TEXT DEFAULT CURRENT_TIMESTAMP,
                mission TEXT, numero INTEGER, reussi INTEGER,
                code TEXT, sortie TEXT)"""
        )

    def noter(self, mission, numero, reussi, code, sortie):
        with self.db:
            self.db.execute(
                "INSERT INTO essais(mission,numero,reussi,code,sortie) VALUES(?,?,?,?,?)",
                (mission, numero, int(reussi), code, sortie),
            )

    def historique(self):
        return self.db.execute(
            "SELECT date, mission, numero, reussi FROM essais ORDER BY id"
        ).fetchall()
