"""Thread de détection : capture -> analyse -> machine à états -> signaux vers l'interface.

Chaque image capturée vit quelques centaines de millisecondes en mémoire
vive, puis est libérée. Rien n'est écrit sur le disque, rien n'est envoyé.
"""

from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal

from . import empreintes as emp
from .capture import Captureur, est_noire, reduire, trouver_fenetre_valorant
from .detecteur import AnalyseurEcran, Etat, MachineEtats, Regles


@dataclass
class ConfigService:
    actif: bool = False
    mode_capture: str = "fenetre"
    numero_ecran: int = 1
    exiger_premier_plan: bool = True
    veille_minutes: int = 10


class ServiceDetection(QThread):
    # code de statut, détail lisible
    statut = Signal(str, str)
    # objet Analyse (pour le diagnostic)
    analyse_prete = Signal(object)
    # une sélection d'agents vient d'être confirmée
    selection_ouverte = Signal()
    # type d'écran, empreinte hexadécimale ("" si échec), message
    empreinte_apprise = Signal(str, str, str)
    # Analyse (ou None), message — résultat d'un test sur fichier image
    resultat_fichier = Signal(object, str)

    def __init__(self, regles: Regles, noms_agents: list[str], parent=None) -> None:
        super().__init__(parent)
        self._regles = regles
        self._noms_agents = noms_agents
        self._verrou = threading.Lock()
        self._reveil = threading.Event()
        self._arret = False
        self._config = ConfigService()
        self._empreintes: dict[str, list[str]] = {}
        self._empreintes_modifiees = True
        self._demandes: queue.Queue = queue.Queue()
        self._veille_jusqua = 0.0
        self._dernier_statut: tuple[str, str] | None = None
        self.moteur_nom = "—"

    # ----------------------------------------------------- API (thread UI)
    def configurer(self, **valeurs) -> None:
        with self._verrou:
            for cle, valeur in valeurs.items():
                if hasattr(self._config, cle):
                    setattr(self._config, cle, valeur)
            if not self._config.actif:
                self._veille_jusqua = 0.0
        self._reveil.set()

    def definir_empreintes(self, empreintes_hex: dict[str, list[str]]) -> None:
        with self._verrou:
            self._empreintes = {t: list(l) for t, l in empreintes_hex.items()}
            self._empreintes_modifiees = True
        self._reveil.set()

    def demander_empreinte(self, type_: str) -> None:
        self._demandes.put(("empreinte", type_))
        self._reveil.set()

    def analyser_fichier(self, chemin: str) -> None:
        self._demandes.put(("fichier", chemin))
        self._reveil.set()

    def reprendre(self) -> None:
        with self._verrou:
            self._veille_jusqua = 0.0
        self._reveil.set()

    def arreter(self) -> None:
        self._arret = True
        self._reveil.set()
        self.wait(5000)

    # --------------------------------------------------- outils internes
    def _lire_config(self) -> ConfigService:
        with self._verrou:
            return ConfigService(**vars(self._config))

    def _attendre(self, secondes: float) -> None:
        self._reveil.wait(max(0.0, secondes))
        self._reveil.clear()

    def _emettre(self, code: str, detail: str = "") -> None:
        if (code, detail) != self._dernier_statut:
            self._dernier_statut = (code, detail)
            self.statut.emit(code, detail)

    def _zone_capture(self, captureur: Captureur, cfg: ConfigService):
        """Renvoie (zone, None) si on peut regarder, sinon (None, (code, explication))."""
        if cfg.mode_capture == "ecran":
            ecrans = captureur.ecrans()
            if not ecrans:
                return None, ("erreur", "Aucun écran trouvé.")
            return ecrans[min(cfg.numero_ecran, len(ecrans)) - 1], None
        fenetre = trouver_fenetre_valorant()
        if fenetre is None:
            return None, ("jeu_absent", "VALORANT n'est pas ouvert : rien n'est capturé.")
        if fenetre.reduite:
            return None, ("jeu_masque", "VALORANT est réduit : rien n'est capturé.")
        if cfg.exiger_premier_plan and not fenetre.premier_plan:
            return None, ("jeu_masque", "VALORANT n'est pas au premier plan : rien n'est capturé.")
        return {"left": fenetre.x, "top": fenetre.y, "width": fenetre.largeur, "height": fenetre.hauteur}, None

    def _traiter_demandes(self, captureur: Captureur, analyseur: AnalyseurEcran) -> None:
        while True:
            try:
                genre, valeur = self._demandes.get_nowait()
            except queue.Empty:
                return
            if genre == "empreinte":
                zone, raison = self._zone_capture(captureur, self._lire_config())
                if zone is None:
                    self.empreinte_apprise.emit(valeur, "", f"Impossible : {raison[1]}")
                    continue
                try:
                    image = captureur.capturer(zone)
                except Exception as exc:  # noqa: BLE001
                    self.empreinte_apprise.emit(valeur, "", f"Capture impossible : {exc}")
                    continue
                if est_noire(image):
                    self.empreinte_apprise.emit(
                        valeur, "", "La capture est noire : passe VALORANT en « Plein écran fenêtré »."
                    )
                else:
                    self.empreinte_apprise.emit(valeur, emp.vers_hex(emp.calculer(image, valeur)), "Empreinte enregistrée.")
                del image
            elif genre == "fichier":
                try:
                    donnees = np.fromfile(valeur, dtype=np.uint8)
                    image = cv2.imdecode(donnees, cv2.IMREAD_COLOR)
                    if image is None:
                        raise ValueError("format d'image non reconnu")
                    image = reduire(image)
                    resultat = analyseur.analyser(image)
                    del image, donnees
                    self.resultat_fichier.emit(resultat, "")
                except Exception as exc:  # noqa: BLE001
                    self.resultat_fichier.emit(None, f"Analyse impossible : {exc}")

    # -------------------------------------------------------------- boucle
    def run(self) -> None:  # noqa: C901 - boucle principale volontairement linéaire
        self._emettre("initialisation", "Chargement du moteur de lecture local…")
        moteur = None
        erreur_ocr = ""
        try:
            from .ocr import MoteurOCR

            moteur = MoteurOCR(fils=2)
            self.moteur_nom = MoteurOCR.nom
        except Exception as exc:  # noqa: BLE001
            erreur_ocr = f"{type(exc).__name__}: {exc}"
            self.moteur_nom = "indisponible"

        analyseur = AnalyseurEcran(moteur, self._regles, self._noms_agents)
        machine = MachineEtats()
        captureur = Captureur()
        try:
            while not self._arret:
                with self._verrou:
                    if self._empreintes_modifiees:
                        analyseur.definir_empreintes(self._empreintes)
                        self._empreintes_modifiees = False
                    a_des_empreintes = any(self._empreintes.values())

                self._traiter_demandes(captureur, analyseur)
                cfg = self._lire_config()

                if not cfg.actif:
                    machine.reinitialiser()
                    self._emettre("desactivee", "Aucune capture n'est faite.")
                    self._attendre(1.0)
                    continue

                if moteur is None and not a_des_empreintes:
                    self._emettre(
                        "erreur",
                        "Lecture de texte indisponible "
                        f"({erreur_ocr}). Apprends une empreinte dans les outils avancés pour détecter sans OCR.",
                    )
                    self._attendre(2.0)
                    continue

                maintenant = time.monotonic()
                with self._verrou:
                    veille = self._veille_jusqua
                if veille > maintenant:
                    reste = int(veille - maintenant)
                    self._emettre("veille", f"Reprise automatique dans {reste // 60}:{reste % 60:02d}")
                    self._attendre(1.0)
                    continue

                debut = time.perf_counter()
                try:
                    zone, raison = self._zone_capture(captureur, cfg)
                    if zone is None:
                        machine.reinitialiser()
                        self._emettre(*raison)
                        self._attendre(1.5)
                        continue
                    image = captureur.capturer(zone)
                    noire = est_noire(image)
                    analyse = analyseur.analyser(image)
                    analyse.capture_noire = noire
                    del image  # l'image n'existe plus nulle part
                except Exception as exc:  # noqa: BLE001
                    self._emettre("erreur", f"Problème de capture : {exc}")
                    self._attendre(2.0)
                    continue

                transition = machine.mettre_a_jour(analyse, time.monotonic())
                self.analyse_prete.emit(analyse)

                for evenement in transition.evenements:
                    if evenement == "selection_ouverte":
                        self.selection_ouverte.emit()
                    elif evenement == "selection_terminee" and cfg.veille_minutes > 0:
                        with self._verrou:
                            self._veille_jusqua = time.monotonic() + cfg.veille_minutes * 60

                if noire:
                    self._emettre(
                        "attente",
                        "Capture noire : passe VALORANT en « Plein écran fenêtré » pour que la détection fonctionne.",
                    )
                elif transition.etat == Etat.SELECTION:
                    self._emettre("selection", "Choisis ton agent toi-même dans VALORANT.")
                elif transition.etat == Etat.NON_CONFIRME:
                    self._emettre("non_confirme", "Indices insuffisants : aucune alerte n'est envoyée.")
                elif transition.etat == Etat.MATCH_TROUVE:
                    self._emettre("match", "La sélection des agents devrait s'ouvrir.")
                elif transition.file_attente:
                    self._emettre("attente", "File d'attente détectée.")
                else:
                    cible = "de la fenêtre VALORANT" if cfg.mode_capture == "fenetre" else "de l'écran choisi"
                    self._emettre("attente", f"Analyse locale {cible}, environ une fois par seconde.")

                rapide = transition.etat in (Etat.MATCH_TROUVE, Etat.NON_CONFIRME)
                intervalle = 0.5 if rapide else 1.0
                self._attendre(max(0.05, intervalle - (time.perf_counter() - debut)))
        finally:
            captureur.fermer()
