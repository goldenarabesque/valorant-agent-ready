"""App settings, saved as JSON in the user folder.

Saved content: favorite agent, interface and detection options, calibration
fingerprints (256 bits each, no image).
Never a Riot ID, a password or any account data.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime
from pathlib import Path

from . import NOM_APP

COINS = ("haut-droite", "haut-gauche", "bas-droite", "bas-gauche")
FENETRE = ("normale", "reduite")
MODES_CAPTURE = ("fenetre", "ecran")
VEILLES = (0, 5, 10, 20, 40)
TYPES_EMPREINTE = ("selection", "match_trouve")
MAX_EMPREINTES = 6


def dossier_config() -> Path:
    """Settings folder: %APPDATA%\\VALORANT Agent Ready on Windows."""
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

    # Detection
    detection_active: bool = False          # off by default (privacy)
    mode_capture: str = "fenetre"           # "fenetre" = VALORANT window only
    numero_ecran: int = 1                   # only used in "ecran" mode
    exiger_premier_plan: bool = True        # only look when VALORANT is in the foreground
    veille_minutes: int = 10                # pause after agent select (saves CPU)

    # Alerts
    notifications: bool = True
    notif_windows: bool = True
    fiche_agent: bool = True
    coin_fiche: str = "haut-droite"
    son: bool = False

    # Window
    fenetre: str = "normale"

    # Weekly check for agents released after this version (profiles and images are bundled)
    portraits_auto: bool = True
    portraits_maj: str = ""                 # date of the last successful download (YYYY-MM-DD)

    # Updates from the project's GitHub releases (see mise_a_jour.py)
    maj_verifier: bool = True               # check at launch, then every 12 hours
    maj_auto: bool = True                   # installed version: download, check and install by itself
    maj_derniere: str = ""                  # last successful check (ISO date and time)

    # Misc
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
            # Only accept the right type (bool doesn't count as int here).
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
        if self.maj_derniere:
            try:
                datetime.fromisoformat(self.maj_derniere)
            except ValueError:
                self.maj_derniere = ""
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
