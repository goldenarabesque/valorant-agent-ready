"""Réglages de l'application, enregistrés en JSON dans le dossier utilisateur.

Contenu enregistré : agent préféré, options d'interface et de détection,
empreintes de calibration (256 bits chacune, aucune image).
Jamais d'identifiant Riot, de mot de passe ou de donnée de compte.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import NOM_APP

COINS = ("haut-droite", "haut-gauche", "bas-droite", "bas-gauche")
FENETRE = ("normale", "reduite")
MODES_CAPTURE = ("fenetre", "ecran")
VEILLES = (0, 5, 10, 20, 40)
TYPES_EMPREINTE = ("selection", "match_trouve")
MAX_EMPREINTES = 6


def dossier_config() -> Path:
    """Dossier des réglages : %APPDATA%\\VALORANT Agent Ready sous Windows."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    dossier = base / NOM_APP
    dossier.mkdir(parents=True, exist_ok=True)
    return dossier


def _empreintes_vides() -> dict:
    return {t: [] for t in TYPES_EMPREINTE}


@dataclass
class Reglages:
    agent_prefere: str = "Jett"

    # Détection
    detection_active: bool = False          # désactivée par défaut (confidentialité)
    mode_capture: str = "fenetre"           # "fenetre" = fenêtre VALORANT seulement
    numero_ecran: int = 1                   # utilisé seulement en mode "ecran"
    exiger_premier_plan: bool = True        # ne regarder que si VALORANT est au premier plan
    veille_minutes: int = 10                # pause après une sélection (économie CPU)

    # Alertes
    notifications: bool = True
    notif_windows: bool = True
    fiche_agent: bool = True
    coin_fiche: str = "haut-droite"
    son: bool = False

    # Fenêtre
    fenetre: str = "normale"

    # Portraits des agents (téléchargés au premier lancement, mis à jour chaque semaine)
    portraits_auto: bool = True
    portraits_maj: str = ""                 # date du dernier téléchargement réussi (AAAA-MM-JJ)

    # Divers
    confidentialite_acceptee: bool = False
    empreintes: dict = field(default_factory=_empreintes_vides)

    # ------------------------------------------------------------------ E/S
    @staticmethod
    def chemin_defaut() -> Path:
        return dossier_config() / "reglages.json"

    @classmethod
    def charger(cls, chemin: Path | None = None) -> "Reglages":
        chemin = chemin or cls.chemin_defaut()
        reglages = cls()
        try:
            brut = json.loads(Path(chemin).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return reglages
        if not isinstance(brut, dict):
            return reglages
        for f in fields(cls):
            if f.name not in brut:
                continue
            valeur = brut[f.name]
            defaut = getattr(reglages, f.name)
            # On n'accepte que le bon type (bool n'est pas un int ici).
            if isinstance(defaut, bool):
                if isinstance(valeur, bool):
                    setattr(reglages, f.name, valeur)
            elif isinstance(defaut, int):
                if isinstance(valeur, int) and not isinstance(valeur, bool):
                    setattr(reglages, f.name, valeur)
            elif isinstance(defaut, type(valeur)):
                setattr(reglages, f.name, valeur)
        reglages._valider()
        return reglages

    def enregistrer(self, chemin: Path | None = None) -> None:
        chemin = Path(chemin or self.chemin_defaut())
        self._valider()
        temporaire = chemin.with_suffix(".tmp")
        temporaire.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporaire, chemin)

    # ------------------------------------------------------------ validation
    def _valider(self) -> None:
        if self.coin_fiche not in COINS:
            self.coin_fiche = "haut-droite"
        if self.fenetre not in FENETRE:
            self.fenetre = "normale"
        if self.mode_capture not in MODES_CAPTURE:
            self.mode_capture = "fenetre"
        if self.veille_minutes not in VEILLES:
            self.veille_minutes = 10
        self.numero_ecran = max(1, min(int(self.numero_ecran), 8))
        if not (self.portraits_maj == "" or (len(self.portraits_maj) == 10 and self.portraits_maj[4] == "-")):
            self.portraits_maj = ""
        if not isinstance(self.agent_prefere, str) or not self.agent_prefere.strip():
            self.agent_prefere = "Jett"
        propres = _empreintes_vides()
        if isinstance(self.empreintes, dict):
            for type_ in TYPES_EMPREINTE:
                liste = self.empreintes.get(type_, [])
                if isinstance(liste, list):
                    valides = [
                        e for e in liste
                        if isinstance(e, str) and len(e) == 64 and all(c in "0123456789abcdef" for c in e)
                    ]
                    propres[type_] = valides[-MAX_EMPREINTES:]
        self.empreintes = propres
