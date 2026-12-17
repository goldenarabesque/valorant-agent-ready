"""Check for agents released after this version (one of the two network accesses, with the update check).

Every agent known when this version was built ships with the app: profile, icon, portrait,
background and ability icons (see profils.py). On first launch, then at most once a week,
the app can read the public agent list from valorant-api.com (a community API that serves
Riot Games' content). Only agents missing from the app are downloaded, into the settings
folder. The request sends no personal data: no capture, no ID, no setting.

The images remain the property of Riot Games.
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

from . import garde_reseau, profils
from .agents import ROLES, cle_agent
from .config import dossier_config

URL_API = "https://valorant-api.com/v1/agents?isPlayableCharacter=true&language=en-US"
HOTES = ("valorant-api.com", "media.valorant-api.com")
ROLES_API = {"Duelist": "Duelist", "Initiator": "Initiator", "Controller": "Controller", "Sentinel": "Sentinel"}
INTERVALLE_MAJ_JOURS = 7
TAILLE_MAX_IMAGE = 3 * 1024 * 1024
TAILLE_MAX_JSON = 8 * 1024 * 1024
# app image type -> API field
IMAGES_API = {"icon": "displayIcon", "portrait": "fullPortrait", "background": "background"}
ENTETE_PNG = b"\x89PNG\r\n\x1a\n"

MENTION_RIOT = (
    "VALORANT Agent Ready isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games "
    "or anyone officially involved in producing or managing Riot Games properties. Riot Games, VALORANT and all "
    "associated properties are trademarks or registered trademarks of Riot Games, Inc."
)


def portraits_installes() -> int:
    """Number of agents with an icon available: bundled, downloaded, or from an older version."""
    cles = set(profils.cles_embarquees())
    for dossier, motif in ((profils.dossier_agents_telecharges(), "*/icon.png"), (dossier_config() / "portraits", "*.png")):
        if dossier.exists():
            cles.update(f.parent.name if f.name == "icon.png" else f.stem for f in dossier.glob(motif))
    return len(cles)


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
    verifies: int = 0                 # agents listed by the API
    telecharges: int = 0              # new agents whose images were downloaded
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


def _ecrire_atomique(chemin: Path, donnees: bytes) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_suffix(".tmp")
    temporaire.write_bytes(donnees)
    os.replace(temporaire, chemin)


def _image(url: str, hotes_permis: set[str]) -> bytes:
    if (urlparse(url).hostname or "").lower() not in hotes_permis:
        raise ValueError("unexpected image address, skipped")
    image = _lire(url, TAILLE_MAX_IMAGE)
    if not image.startswith(ENTETE_PNG):
        raise ValueError("not a PNG image")
    return image


def _enregistrer_profils(nouveaux: list[dict], fichier: Path) -> None:
    """Adds or replaces downloaded profiles in the settings folder."""
    contenu: dict = {}
    if fichier.exists():
        try:
            contenu = json.loads(fichier.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            contenu = {}
    if not isinstance(contenu, dict) or not isinstance(contenu.get("agents"), list):
        contenu = {"agents": []}
    par_cle = {cle_agent(str(a.get("nom", ""))): a for a in contenu["agents"] if isinstance(a, dict)}
    for p in nouveaux:
        par_cle[cle_agent(p["nom"])] = p
    contenu["agents"] = sorted(par_cle.values(), key=lambda a: cle_agent(str(a.get("nom", ""))))
    _ecrire_atomique(fichier, json.dumps(contenu, ensure_ascii=False, indent=2).encode("utf-8"))


def telecharger(
    agents_connus: set[str],
    progression: Callable[[int, int, str], None] | None = None,
    url_api: str = URL_API,
    hotes: tuple[str, ...] = HOTES,
    dossier: Path | None = None,
    fichier_agents_perso: Path | None = None,
    fichier_profils: Path | None = None,
    embarques: set[str] | frozenset[str] | None = None,
) -> Resultat:
    """Reads the public agent list and downloads the agents the app doesn't have yet."""
    dossier = dossier or profils.dossier_agents_telecharges()
    fichier_profils = fichier_profils or profils.fichier_profils_telecharges()
    embarques = profils.cles_embarquees() if embarques is None else embarques
    resultat = Resultat()
    nouveaux: list[dict] = []
    nouveaux_profils: list[dict] = []
    hotes_permis = {h.lower() for h in hotes}

    with garde_reseau.autoriser(*hotes):
        donnees = json.loads(_lire(url_api, TAILLE_MAX_JSON).decode("utf-8"))
        liste = [a for a in donnees.get("data", []) if isinstance(a, dict)]
        resultat.verifies = len(liste)
        for i, agent in enumerate(liste, start=1):
            nom = str(agent.get("displayName") or "").strip()
            cle = cle_agent(nom)
            if progression:
                progression(i, len(liste), nom)
            if not cle or cle in embarques:
                continue  # bundled with the app: nothing to download
            if not agent.get("displayIcon"):
                continue
            try:
                # the icon is required; the other images are a bonus
                _ecrire_atomique(dossier / cle / "icon.png", _image(str(agent["displayIcon"]), hotes_permis))
            except (OSError, ValueError) as exc:
                resultat.erreurs.append(f"{nom}: {exc}")
                continue
            for type_, champ in IMAGES_API.items():
                url = str(agent.get(champ) or "")
                if type_ == "icon" or not url:
                    continue
                try:
                    _ecrire_atomique(dossier / cle / f"{type_}.png", _image(url, hotes_permis))
                except (OSError, ValueError) as exc:
                    resultat.erreurs.append(f"{nom} ({type_}): {exc}")
            competences = []
            for c in agent.get("abilities") or []:
                emplacement = str((c or {}).get("slot") or "")
                if emplacement not in profils.TOUCHES:
                    continue
                icone = None
                if c.get("displayIcon"):
                    relatif = f"abilities/{emplacement.lower()}.png"
                    try:
                        _ecrire_atomique(dossier / cle / relatif, _image(str(c["displayIcon"]), hotes_permis))
                        icone = relatif
                    except (OSError, ValueError) as exc:
                        resultat.erreurs.append(f"{nom} ({emplacement}): {exc}")
                competences.append({
                    "emplacement": emplacement,
                    "touche": profils.TOUCHES[emplacement],
                    "nom": str(c.get("displayName") or "").strip(),
                    "description": profils.texte_brut(c.get("description", "")),
                    "icone": icone,
                })
            resultat.telecharges += 1
            role = ROLES_API.get(str((agent.get("role") or {}).get("displayName", "")), ROLES[0])
            couleurs = list(profils.couleurs_propres(agent.get("backgroundGradientColors")))
            nouveaux_profils.append({
                "nom": nom,
                "uuid": str(agent.get("uuid") or ""),
                "role": role,
                "description": profils.texte_brut(agent.get("description", "")),
                "couleurs": couleurs,
                "competences": competences,
            })
            if cle not in agents_connus:
                nouveaux.append({"nom": nom, "role": role, "sigle": cle[:2].upper(),
                                 "couleur": profils.couleur_vive(couleurs[0])})
                resultat.nouveaux_agents.append(nom)

    if nouveaux_profils:
        _enregistrer_profils(nouveaux_profils, fichier_profils)
        profils.vider_cache()
    if nouveaux:
        _ajouter_agents_perso(nouveaux, fichier_agents_perso or dossier_config() / "agents.json")
    return resultat
