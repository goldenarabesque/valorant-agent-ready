"""Agent portrait download.

The public agent images are fetched from valorant-api.com (a community API that
serves Riot Games' visuals) on first launch, then at most once a week, and kept
in the settings folder. They are not bundled with the app. The request sends no
personal data: no capture, no ID, no setting.

The portraits remain the property of Riot Games and are used under its policy
for (non-commercial) fan projects.
"""

from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from . import garde_reseau
from .agents import ROLES, cle_agent
from .config import dossier_config

URL_API = "https://valorant-api.com/v1/agents?isPlayableCharacter=true"
HOTES = ("valorant-api.com", "media.valorant-api.com")
ROLES_API = {"Duelist": "Duelist", "Initiator": "Initiator", "Controller": "Controller", "Sentinel": "Sentinel"}
INTERVALLE_MAJ_JOURS = 7
TAILLE_MAX_IMAGE = 3 * 1024 * 1024
TAILLE_MAX_JSON = 8 * 1024 * 1024
ENTETE_PNG = b"\x89PNG\r\n\x1a\n"

MENTION_RIOT = (
    "VALORANT Agent Ready isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games "
    "or anyone officially involved in producing or managing Riot Games properties. Riot Games, VALORANT and all "
    "associated properties are trademarks or registered trademarks of Riot Games, Inc."
)


def dossier_portraits() -> Path:
    d = dossier_config() / "portraits"
    d.mkdir(parents=True, exist_ok=True)
    return d


def portraits_installes() -> int:
    d = dossier_config() / "portraits"
    return len(list(d.glob("*.png"))) if d.exists() else 0


def doit_telecharger(auto: bool, installes: int, derniere_maj: str, aujourd_hui: date | None = None) -> bool:
    """First launch (no portraits) or last refresh at least a week old."""
    if not auto:
        return False
    if installes == 0:
        return True
    try:
        jours = ((aujourd_hui or date.today()) - date.fromisoformat(derniere_maj)).days
    except ValueError:
        return True
    return jours >= INTERVALLE_MAJ_JOURS


@dataclass
class Resultat:
    telecharges: int = 0
    nouveaux_agents: list[str] = field(default_factory=list)
    erreurs: list[str] = field(default_factory=list)


def _lire(url: str, limite: int) -> bytes:
    requete = urllib.request.Request(url, headers={"User-Agent": "VALORANT-Agent-Ready"})
    with urllib.request.urlopen(requete, timeout=20) as reponse:  # noqa: S310 - hosts filtered by the guard
        donnees = reponse.read(limite + 1)
    if len(donnees) > limite:
        raise ValueError("response too large")
    return donnees


def _ajouter_agents_perso(nouveaux: list[dict], fichier: Path) -> None:
    """Adds missing agents to the user's agents.json without overwriting anything."""
    contenu: dict = {}
    if fichier.exists():
        try:
            contenu = json.loads(fichier.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return  # unreadable user file: leave it alone
    if not isinstance(contenu, dict):
        return
    liste = contenu.setdefault("agents", [])
    deja = {cle_agent(str(a.get("nom", ""))) for a in liste if isinstance(a, dict)}
    for agent in nouveaux:
        if cle_agent(agent["nom"]) not in deja:
            liste.append(agent)
    temporaire = fichier.with_suffix(".tmp")
    temporaire.write_text(json.dumps(contenu, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporaire, fichier)


def telecharger(
    agents_connus: set[str],
    progression: Callable[[int, int, str], None] | None = None,
    url_api: str = URL_API,
    hotes: tuple[str, ...] = HOTES,
    dossier: Path | None = None,
    fichier_agents_perso: Path | None = None,
) -> Resultat:
    dossier = dossier or dossier_portraits()
    dossier.mkdir(parents=True, exist_ok=True)
    resultat = Resultat()
    nouveaux: list[dict] = []
    hotes_permis = {h.lower() for h in hotes}

    with garde_reseau.autoriser(*hotes):
        donnees = json.loads(_lire(url_api, TAILLE_MAX_JSON).decode("utf-8"))
        liste = [a for a in donnees.get("data", []) if isinstance(a, dict)]
        for i, agent in enumerate(liste, start=1):
            nom = str(agent.get("displayName") or "").strip()
            url = str(agent.get("displayIcon") or "")
            cle = cle_agent(nom)
            if progression:
                progression(i, len(liste), nom)
            if not cle or not url:
                continue
            if (urlparse(url).hostname or "").lower() not in hotes_permis:
                resultat.erreurs.append(f"{nom}: unexpected image address, skipped")
                continue
            try:
                image = _lire(url, TAILLE_MAX_IMAGE)
                if not image.startswith(ENTETE_PNG):
                    raise ValueError("not a PNG image")
                temporaire = dossier / f"{cle}.tmp"
                temporaire.write_bytes(image)
                os.replace(temporaire, dossier / f"{cle}.png")
                resultat.telecharges += 1
            except (OSError, ValueError) as exc:
                resultat.erreurs.append(f"{nom} : {exc}")
                continue
            if cle not in agents_connus:
                role = ROLES_API.get(str((agent.get("role") or {}).get("displayName", "")), ROLES[0])
                nouveaux.append({"nom": nom, "role": role, "sigle": cle[:2].upper()})
                resultat.nouveaux_agents.append(nom)

    if nouveaux:
        _ajouter_agents_perso(nouveaux, fichier_agents_perso or dossier_config() / "agents.json")
    return resultat
