"""Configurable agent list."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .config import dossier_config

DOSSIER_DONNEES = Path(__file__).resolve().parent / "donnees"

ROLES = ("Duelist", "Initiator", "Controller", "Sentinel")
ROLES_PLURIEL = {
    "Duelist": "Duelists",
    "Initiator": "Initiators",
    "Controller": "Controllers",
    "Sentinel": "Sentinels",
}
# Role names accepted from older agents.json files
ALIAS_ROLES = {"Duelliste": "Duelist", "Initiateur": "Initiator", "Contrôleur": "Controller", "Sentinelle": "Sentinel"}
COULEURS_ROLES = {
    "Duelist": "#FF4655",
    "Initiator": "#F2B33D",
    "Controller": "#9B8CFF",
    "Sentinel": "#1FD8A4",
}


def cle_agent(nom: str) -> str:
    """"KAY/O" -> "kayo": used for icon file names and comparisons."""
    t = unicodedata.normalize("NFKD", nom)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", t.lower())


@dataclass(frozen=True)
class Agent:
    nom: str
    role: str
    sigle: str
    couleur: str

    @property
    def cle(self) -> str:
        return cle_agent(self.nom)


def _depuis_dict(d: dict) -> Agent | None:
    nom = str(d.get("nom", "")).strip()
    if not nom:
        return None
    role = ALIAS_ROLES.get(str(d.get("role")), d.get("role"))
    role = role if role in ROLES else ROLES[0]
    sigle = str(d.get("sigle") or cle_agent(nom)[:2]).upper()[:2]
    couleur = str(d.get("couleur") or COULEURS_ROLES[role])
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", couleur):
        couleur = COULEURS_ROLES[role]
    return Agent(nom, role, sigle, couleur)


def charger_agents(fichier_perso: Path | None = None) -> list[Agent]:
    """Bundled agents + the user's additions and edits (agents.json in the settings folder)."""
    base = json.loads((DOSSIER_DONNEES / "agents.json").read_text(encoding="utf-8"))
    agents: dict[str, Agent] = {}
    for d in base.get("agents", []):
        a = _depuis_dict(d)
        if a:
            agents[a.cle] = a

    fichier_perso = fichier_perso or dossier_config() / "agents.json"
    if fichier_perso.exists():
        try:
            perso = json.loads(fichier_perso.read_text(encoding="utf-8"))
            for d in perso.get("agents", []):
                a = _depuis_dict(d) if isinstance(d, dict) else None
                if a:
                    agents[a.cle] = a
            for nom in perso.get("retirer", []):
                agents.pop(cle_agent(str(nom)), None)
        except (OSError, ValueError, AttributeError):
            pass  # invalid user file: keep the bundled list

    return sorted(agents.values(), key=lambda a: a.cle)


def trouver_agent(agents: list[Agent], nom: str) -> Agent | None:
    cle = cle_agent(nom)
    return next((a for a in agents if a.cle == cle), None)
