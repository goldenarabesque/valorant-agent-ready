"""Liste configurable des agents."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .config import dossier_config

DOSSIER_DONNEES = Path(__file__).resolve().parent / "donnees"

ROLES = ("Duelliste", "Initiateur", "Contrôleur", "Sentinelle")
ROLES_PLURIEL = {
    "Duelliste": "Duellistes",
    "Initiateur": "Initiateurs",
    "Contrôleur": "Contrôleurs",
    "Sentinelle": "Sentinelles",
}
COULEURS_ROLES = {
    "Duelliste": "#FF4655",
    "Initiateur": "#F2B33D",
    "Contrôleur": "#9B8CFF",
    "Sentinelle": "#1FD8A4",
}


def cle_agent(nom: str) -> str:
    """« KAY/O » -> « kayo » : sert aux noms de fichiers d'icônes et aux comparaisons."""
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
    role = d.get("role") if d.get("role") in ROLES else "Duelliste"
    sigle = str(d.get("sigle") or cle_agent(nom)[:2]).upper()[:2]
    couleur = str(d.get("couleur") or COULEURS_ROLES[role])
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", couleur):
        couleur = COULEURS_ROLES[role]
    return Agent(nom, role, sigle, couleur)


def charger_agents(fichier_perso: Path | None = None) -> list[Agent]:
    """Agents fournis + ajouts/modifications de l'utilisateur (agents.json dans le dossier des réglages)."""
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
            pass  # fichier perso invalide : on garde la liste fournie

    return sorted(agents.values(), key=lambda a: a.cle)


def trouver_agent(agents: list[Agent], nom: str) -> Agent | None:
    cle = cle_agent(nom)
    return next((a for a in agents if a.cle == cle), None)
