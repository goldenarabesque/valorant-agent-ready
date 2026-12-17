"""Agent profiles: description, abilities, official colors and images.

The profiles and images of every agent known when this version was built are bundled
with the app (donnees/profils.json and donnees/agents/<key>/). Agents released later are
added by the optional update check (portraits.py), which stores them in the settings
folder; bundled data always wins over downloaded data for the same agent.

Agent names, descriptions and images are the property of Riot Games (unofficial fan project,
not endorsed by Riot Games); they are not covered by the repository's MIT license.
"""

from __future__ import annotations

import colorsys
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .agents import DOSSIER_DONNEES, cle_agent
from .config import dossier_config

DOSSIER_IMAGES = DOSSIER_DONNEES / "agents"
DOSSIER_ROLES = DOSSIER_DONNEES / "roles"
FICHIER_PROFILS = DOSSIER_DONNEES / "profils.json"

TYPES_IMAGES = ("icon", "portrait", "background")
TOUCHES = {"Grenade": "C", "Ability1": "Q", "Ability2": "E", "Ultimate": "X", "Passive": "Passive"}
ORDRE_EMPLACEMENTS = ("Grenade", "Ability1", "Ability2", "Ultimate", "Passive")
COULEURS_DEFAUT = ("#3A4A66", "#0F1923", "#3A4A66", "#0F1923")


@dataclass(frozen=True)
class Competence:
    emplacement: str      # API slot: Grenade, Ability1, Ability2, Ultimate, Passive
    touche: str           # default key: C, Q, E, X (or "Passive")
    nom: str
    description: str
    icone: Path | None


@dataclass(frozen=True)
class Profil:
    cle: str
    nom: str
    role: str
    description: str
    couleurs: tuple[str, ...]   # official background gradient, #RRGGBB
    competences: tuple[Competence, ...]

    @property
    def couleur(self) -> str:
        """Main official color (first gradient stop)."""
        return self.couleurs[0]


def dossier_agents_telecharges() -> Path:
    """Images of agents downloaded after this version (settings folder)."""
    return dossier_config() / "agents"


def fichier_profils_telecharges() -> Path:
    return dossier_config() / "profils.json"


def texte_brut(texte: str) -> str:
    """Removes the API's color tags (<whitebold>, <debuffred>…) and Windows line breaks."""
    texte = re.sub(r"</?[a-zA-Z]*>", "", str(texte or ""))
    texte = texte.replace("\r\n", "\n").replace("\u00a0", " ")
    return re.sub(r" +\n", "\n", texte).strip()


def couleur_vive(hexa: str, luminosite_min: float = 0.88, saturation: float = 0.9) -> str:
    """Brighter version of an official (often dark) agent color, readable on the dark UI."""
    hexa = hexa.lstrip("#")[:6]
    r, g, b = (int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    r, g, b = colorsys.hsv_to_rgb(h, min(1.0, s * saturation), max(v, luminosite_min))
    return "#%02X%02X%02X" % tuple(round(c * 255) for c in (r, g, b))


def couleurs_propres(valeurs) -> tuple[str, ...]:
    propres = []
    for v in valeurs if isinstance(valeurs, list) else []:
        v = str(v).strip()
        v = v if v.startswith("#") else "#" + v
        if re.fullmatch(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", v):
            propres.append(v[:7].upper())
    return tuple(propres) if propres else COULEURS_DEFAUT


def _lire(chemin: Path, dossier_images: Path) -> dict[str, Profil]:
    try:
        contenu = json.loads(chemin.read_text(encoding="utf-8"))
        liste = contenu.get("agents", [])
    except (OSError, ValueError, AttributeError):
        return {}
    profils: dict[str, Profil] = {}
    for d in liste if isinstance(liste, list) else []:
        if not isinstance(d, dict):
            continue
        nom = str(d.get("nom", "")).strip()
        cle = cle_agent(nom)
        if not cle:
            continue
        competences = []
        for c in d.get("competences") or []:
            if not isinstance(c, dict) or c.get("emplacement") not in TOUCHES:
                continue
            icone = c.get("icone")
            chemin_icone = dossier_images / cle / str(icone) if icone else None
            competences.append(Competence(
                emplacement=c["emplacement"],
                touche=TOUCHES[c["emplacement"]],
                nom=str(c.get("nom", "")).strip(),
                description=texte_brut(c.get("description", "")),
                icone=chemin_icone if chemin_icone and chemin_icone.is_file() else None,
            ))
        competences.sort(key=lambda c: ORDRE_EMPLACEMENTS.index(c.emplacement))
        profils[cle] = Profil(
            cle=cle,
            nom=nom,
            role=str(d.get("role", "")),
            description=texte_brut(d.get("description", "")),
            couleurs=couleurs_propres(d.get("couleurs")),
            competences=tuple(competences),
        )
    return profils


@lru_cache(maxsize=1)
def charger_profils() -> dict[str, Profil]:
    """Downloaded profiles (newer agents), then bundled ones, which take precedence."""
    profils = _lire(fichier_profils_telecharges(), dossier_agents_telecharges())
    profils.update(_lire(FICHIER_PROFILS, DOSSIER_IMAGES))
    return profils


@lru_cache(maxsize=1)
def cles_embarquees() -> frozenset[str]:
    """Agents whose profile and images ship with the app."""
    return frozenset(_lire(FICHIER_PROFILS, DOSSIER_IMAGES))


def profil(nom_ou_cle: str) -> Profil | None:
    return charger_profils().get(cle_agent(nom_ou_cle))


def chemin_image(cle: str, type_: str) -> Path | None:
    """Bundled image first, then one downloaded for a newer agent."""
    if type_ not in TYPES_IMAGES:
        raise ValueError(f"unknown image type: {type_}")
    for base in (DOSSIER_IMAGES, dossier_agents_telecharges()):
        chemin = base / cle / f"{type_}.png"
        if chemin.is_file():
            return chemin
    return None


def chemin_role(role: str) -> Path | None:
    chemin = DOSSIER_ROLES / f"{role.lower()}.png"
    return chemin if chemin.is_file() else None


def vider_cache() -> None:
    """After an update check added agents."""
    charger_profils.cache_clear()
