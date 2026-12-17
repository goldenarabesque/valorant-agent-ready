"""Image analysis and state machine.

1. `AnalyseurEcran.analyser(image)` returns three scores between 0 and 1:
   match found, agent select, queue.
2. `MachineEtats` smooths these scores over time: agent select is only
   confirmed after several positive analyses in a row.
   When in doubt, the state is "not confirmed" and no alert is sent.
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from enum import Enum
from pathlib import Path

import numpy as np

from . import empreintes as emp
from .config import dossier_config
from .ocr import BlocTexte

DOSSIER_DONNEES = Path(__file__).resolve().parent / "donnees"

SEUIL_CONFIRME = 0.75      # score needed to confirm a screen
SEUIL_INCERTAIN = 0.40     # below: nothing; in between: "not confirmed"
CONFIRMATIONS_SELECTION = 2
CONFIRMATIONS_MATCH = 2
ABSENCES_FIN_SELECTION = 4
DUREE_MAINTIEN_MATCH = 30.0   # seconds that "Match found" stays shown
ANTI_REPETITION = 90.0        # minimum seconds between two agent select alerts
SIMILARITE_MIN = 0.80

# --------------------------------------------------------------------------
# Text
# --------------------------------------------------------------------------
_CONFUSIONS_OCR = str.maketrans({"0": "O", "1": "I", "5": "S", "8": "B"})


def normaliser(texte: str) -> str:
    """Uppercase, no accents or punctuation: "Partie trouvée !" -> "PARTIE TROUVEE"."""
    t = unicodedata.normalize("NFKD", texte)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.upper().replace("ı", "I")
    t = re.sub(r"[^A-Z0-9]+", " ", t)
    return t.strip()


def jetons(texte: str) -> list[str]:
    return normaliser(texte).translate(_CONFUSIONS_OCR).split()


def similarite_expression(expr: list[str], texte: list[str]) -> float:
    """Best similarity between the expression and a run of words in the text.

    Matching works word by word (no match in the middle of a word:
    "BLOCK INCOMING" doesn't contain "LOCK IN"), and tolerates missing or
    extra spaces ("MATCHFOUND").
    """
    if not expr or not texte:
        return 0.0
    cible = "".join(expr)
    k, n = len(expr), len(texte)
    meilleur = 0.0
    for taille in sorted({max(1, k - 1), k, k + 1}):
        if taille > n:
            continue
        for i in range(n - taille + 1):
            fenetre = "".join(texte[i:i + taille])
            if fenetre == cible:
                return 1.0
            meilleur = max(meilleur, SequenceMatcher(None, cible, fenetre).ratio())
    if n < k:
        meilleur = max(meilleur, SequenceMatcher(None, cible, "".join(texte)).ratio())
    return meilleur


@dataclass(frozen=True)
class Unite:
    """Text block, or a line rebuilt from several blocks."""
    texte: str
    confiance: float
    cx: float
    cy: float
    hauteur: float


def regrouper_lignes(blocs: list[BlocTexte]) -> list[Unite]:
    """Returns the blocks + the lines formed by neighboring blocks at the same height."""
    unites = [Unite(b.texte, b.confiance, b.cx, b.cy, b.hauteur) for b in blocs]
    restants = sorted(blocs, key=lambda b: (round(b.cy, 3), b.cx))
    lignes: list[list[BlocTexte]] = []
    for b in restants:
        for ligne in lignes:
            ref = ligne[-1]
            tolerance = 0.6 * max(ref.hauteur, b.hauteur)
            ecart_x = (b.cx - b.largeur / 2) - (ref.cx + ref.largeur / 2)
            if abs(b.cy - ref.cy) <= tolerance and -0.02 <= ecart_x <= 1.5 * max(ref.hauteur, b.hauteur):
                ligne.append(b)
                break
        else:
            lignes.append([b])
    for ligne in lignes:
        if len(ligne) < 2:
            continue
        x0 = min(b.cx - b.largeur / 2 for b in ligne)
        x1 = max(b.cx + b.largeur / 2 for b in ligne)
        unites.append(
            Unite(
                texte=" ".join(b.texte for b in ligne),
                confiance=min(b.confiance for b in ligne),
                cx=(x0 + x1) / 2,
                cy=sum(b.cy for b in ligne) / len(ligne),
                hauteur=max(b.hauteur for b in ligne),
            )
        )
    return unites


# --------------------------------------------------------------------------
# Rules
# --------------------------------------------------------------------------
@dataclass
class Regle:
    zone: tuple[float, float, float, float]
    hauteur_min: float
    poids: float
    expressions: list[tuple[str, list[str], float]]  # (original text, tokens, weight)


@dataclass
class Regles:
    par_ecran: dict[str, list[Regle]]
    noms_agents: dict


def charger_regles(fichier_perso: Path | None = None) -> Regles:
    """Bundled keywords, or the user's own if they created some (mots_cles.json)."""
    fichier_perso = fichier_perso or dossier_config() / "mots_cles.json"
    source = DOSSIER_DONNEES / "mots_cles.json"
    brut = None
    if fichier_perso.exists():
        try:
            brut = json.loads(fichier_perso.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            brut = None
    if not isinstance(brut, dict) or "regles" not in brut:
        brut = json.loads(source.read_text(encoding="utf-8"))

    par_ecran: dict[str, list[Regle]] = {}
    for ecran, liste in brut.get("regles", {}).items():
        regles = []
        for r in liste:
            exprs = []
            for e in r.get("expressions", []):
                if isinstance(e, dict):
                    texte, poids = str(e.get("texte", "")), float(e.get("poids", 1.0))
                else:
                    texte, poids = str(e), 1.0
                if jetons(texte):
                    exprs.append((texte, jetons(texte), max(0.0, min(poids, 1.0))))
            zone = tuple(float(v) for v in r.get("zone", (0, 0, 1, 1)))
            regles.append(Regle(zone, float(r.get("hauteur_min", 0.0)), float(r.get("poids", 1.0)), exprs))
        par_ecran[ecran] = regles
    for ecran in ("match_trouve", "selection", "file_attente"):
        par_ecran.setdefault(ecran, [])
    noms = brut.get("noms_agents", {}) or {}
    return Regles(par_ecran, noms)


# --------------------------------------------------------------------------
# Image analysis
# --------------------------------------------------------------------------
@dataclass
class Analyse:
    score_match: float = 0.0
    score_selection: float = 0.0
    score_file: float = 0.0
    indices: list[str] = field(default_factory=list)
    textes: list[str] = field(default_factory=list)
    duree_ms: float = 0.0
    capture_noire: bool = False
    ocr_disponible: bool = True


def _ou_bruite(scores: list[float]) -> float:
    """Combines independent clues: 1 - product of (1 - s)."""
    reste = 1.0
    for s in scores:
        reste *= 1.0 - max(0.0, min(s, 1.0))
    return 1.0 - reste


def _dans_zone(zone, x: float, y: float) -> bool:
    g, h, d, b = zone
    return g <= x <= d and h <= y <= b


class AnalyseurEcran:
    def __init__(self, moteur_ocr, regles: Regles, noms_agents: list[str]) -> None:
        self.moteur = moteur_ocr
        self.regles = regles
        self.noms_agents = sorted({"".join(jetons(n)) for n in noms_agents if jetons(n)})
        self._empreintes: dict[str, list[int]] = {}

    def definir_empreintes(self, empreintes_hex: dict[str, list[str]]) -> None:
        self._empreintes = {
            t: [emp.depuis_hex(h) for h in liste] for t, liste in (empreintes_hex or {}).items()
        }

    # ---------------------------------------------------------------- texte
    def _score_regles(self, ecran: str, unites: list[Unite]) -> tuple[float, list[str]]:
        scores, indices = [], []
        for regle in self.regles.par_ecran.get(ecran, []):
            meilleur, raison = 0.0, ""
            for u in unites:
                if u.hauteur < regle.hauteur_min or not _dans_zone(regle.zone, u.cx, u.cy):
                    continue
                tj = jetons(u.texte)
                for texte_expr, ej, poids_expr in regle.expressions:
                    sim = similarite_expression(ej, tj)
                    if sim < SIMILARITE_MIN:
                        continue
                    f_sim = 1.0 if sim >= 0.95 else 0.6 + 0.4 * (sim - SIMILARITE_MIN) / (0.95 - SIMILARITE_MIN)
                    f_conf = 0.7 + 0.3 * max(0.0, min(u.confiance, 1.0))
                    # A long sentence (message, document…) containing the expression
                    # isn't an interface element: it barely counts.
                    f_long = 1.0 if len(tj) <= len(ej) + 2 else 0.15
                    s = regle.poids * poids_expr * f_sim * f_conf * f_long
                    if s > meilleur:
                        meilleur = s
                        raison = f"read \"{texte_expr}\" (similarity {sim:.0%}, score {s:.2f})"
            if meilleur > 0:
                scores.append(meilleur)
                indices.append(raison)
        return _ou_bruite(scores), indices

    def _score_noms_agents(self, unites: list[Unite]) -> tuple[float, list[str]]:
        cfg = self.regles.noms_agents
        trouves = set()
        for u in unites:
            tj = jetons(u.texte)
            if not tj or len(tj) > 3:
                continue
            compact = "".join(tj)
            for nom in self.noms_agents:
                if compact == nom or (len(nom) >= 5 and SequenceMatcher(None, nom, compact).ratio() >= 0.9):
                    trouves.add(nom)
        n = len(trouves)
        if n >= int(cfg.get("seuil_fort", 4)):
            s = float(cfg.get("score_fort", 0.5))
        elif n >= int(cfg.get("seuil_faible", 2)):
            s = float(cfg.get("score_faible", 0.3))
        else:
            return 0.0, []
        return s, [f"{n} readable agent names (score {s:.2f})"]

    # ------------------------------------------------------------ empreinte
    def _score_empreinte(self, image: np.ndarray, type_: str) -> tuple[float, list[str]]:
        refs = self._empreintes.get(type_) or []
        if not refs:
            return 0.0, []
        e = emp.calculer(image, type_)
        sim = max(emp.similarite(e, r) for r in refs)
        # ~0.75 or less = different screen; 0.92 and more = same screen.
        s = 0.95 * max(0.0, min(1.0, (sim - 0.80) / (0.92 - 0.80)))
        if s <= 0:
            return 0.0, []
        return s, [f"learned fingerprint matched at {sim:.0%} (score {s:.2f})"]

    # ------------------------------------------------------------- principal
    def analyser(self, image_bgr: np.ndarray) -> Analyse:
        debut = time.perf_counter()
        analyse = Analyse(ocr_disponible=self.moteur is not None)
        unites: list[Unite] = []
        if self.moteur is not None:
            blocs = self.moteur.lire(image_bgr)
            unites = regrouper_lignes(blocs)
            analyse.textes = [b.texte for b in blocs][:40]

        s_match, i_match = self._score_regles("match_trouve", unites)
        e_match, ie_match = self._score_empreinte(image_bgr, "match_trouve")
        s_sel, i_sel = self._score_regles("selection", unites)
        s_noms, i_noms = self._score_noms_agents(unites)
        e_sel, ie_sel = self._score_empreinte(image_bgr, "selection")
        s_file, i_file = self._score_regles("file_attente", unites)

        analyse.score_match = _ou_bruite([s_match, e_match])
        analyse.score_selection = _ou_bruite([s_sel, s_noms, e_sel])
        analyse.score_file = s_file
        analyse.indices = (
            [f"Match: {t}" for t in i_match + ie_match]
            + [f"Agent select: {t}" for t in i_sel + i_noms + ie_sel]
            + [f"Queue: {t}" for t in i_file]
        )
        analyse.duree_ms = (time.perf_counter() - debut) * 1000
        return analyse


# --------------------------------------------------------------------------
# State machine
# --------------------------------------------------------------------------
class Etat(str, Enum):
    ATTENTE = "attente"
    MATCH_TROUVE = "match"
    NON_CONFIRME = "non_confirme"
    SELECTION = "selection"


@dataclass
class Transition:
    etat: Etat
    evenements: list[str] = field(default_factory=list)  # "match_trouve", "selection_ouverte", "selection_terminee"
    file_attente: bool = False


class MachineEtats:
    def __init__(self) -> None:
        self.reinitialiser()
        self._derniere_alerte = -1e9

    def reinitialiser(self) -> None:
        self.etat = Etat.ATTENTE
        self._suite_selection = 0
        self._suite_match = 0
        self._absences = 0
        self._match_depuis = -1e9

    def mettre_a_jour(self, a: Analyse, maintenant: float) -> Transition:
        evenements: list[str] = []
        s, m = a.score_selection, a.score_match
        self._suite_selection = self._suite_selection + 1 if s >= SEUIL_CONFIRME else 0
        self._suite_match = self._suite_match + 1 if m >= SEUIL_CONFIRME else 0

        if self.etat == Etat.SELECTION:
            # Hysteresis: stay in agent select while clues remain.
            if s >= SEUIL_INCERTAIN:
                self._absences = 0
            else:
                self._absences += 1
                if self._absences >= ABSENCES_FIN_SELECTION:
                    self.reinitialiser()
                    evenements.append("selection_terminee")
            return Transition(self.etat, evenements, a.score_file >= SEUIL_CONFIRME)

        if self._suite_selection >= CONFIRMATIONS_SELECTION:
            self.etat = Etat.SELECTION
            self._absences = 0
            if maintenant - self._derniere_alerte >= ANTI_REPETITION:
                evenements.append("selection_ouverte")
                self._derniere_alerte = maintenant
        elif s >= SEUIL_INCERTAIN:
            # A single positive shot, or clues too weak: no conclusion yet.
            self.etat = Etat.NON_CONFIRME
        elif self._suite_match >= CONFIRMATIONS_MATCH:
            if self.etat != Etat.MATCH_TROUVE:
                evenements.append("match_trouve")
            self.etat = Etat.MATCH_TROUVE
            self._match_depuis = maintenant
        elif maintenant - self._match_depuis < DUREE_MAINTIEN_MATCH:
            self.etat = Etat.MATCH_TROUVE
        else:
            self.etat = Etat.ATTENTE
        return Transition(self.etat, evenements, a.score_file >= SEUIL_CONFIRME)
