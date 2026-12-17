"""Secondary windows: privacy and advanced tools."""

from __future__ import annotations

import shutil
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .. import NOM_APP, __version__, mise_a_jour
from ..config import MAX_EMPREINTES, dossier_config
from ..detecteur import DOSSIER_DONNEES, SEUIL_CONFIRME, SEUIL_INCERTAIN, Analyse
from . import theme
from .icones import dossier_icones
from .widgets import BoutonTactique, Interrupteur, LigneReglage, carte

if TYPE_CHECKING:
    from .fenetre import FenetrePrincipale

TEXTE_CONFIDENTIALITE = f"""
<style>
h3 {{ color: {theme.CREME}; margin: 16px 0 4px 0; font-size: 10.5pt; font-weight: 800; letter-spacing: 1.5px; }}
p, li {{ color: #C8CED4; line-height: 145%; }}
b {{ color: {theme.CREME}; }}
code {{ color: {theme.CREME}; }}
.ok {{ color: {theme.VERT}; }}
.non {{ color: {theme.ROUGE}; }}
.num {{ color: {theme.ROUGE}; }}
</style>
<h3><span class="num">01 </span>WHAT THE APP LOOKS AT, AND WHEN</h3>
<ul>
<li>Only the <b>area of the VALORANT window</b>, and only when detection is on, VALORANT is open and,
by default, <b>in the foreground</b>.</li>
<li>About <b>one image per second</b> (two right after <i>Match found</i>), scaled down to 960 pixels wide.</li>
<li>Once agent select has been detected, detection <b>sleeps</b> during the match (adjustable).</li>
</ul>
<h3><span class="num">02 </span>WHAT IT LOOKS FOR</h3>
<ul>
<li>The words <i>MATCH FOUND</i>, <i>LOCK IN</i> and their translations, <b>at specific places</b> on the screen.</li>
<li>A few agent names and, if you calibrated it, the layout of the agent select screen.</li>
</ul>
<h3 class="non">03 WHAT IT NEVER DOES</h3>
<ul>
<li><b>Save, send or share an image.</b> Each capture is analyzed in memory, then discarded.
A network guard blocks every connection, except the two checks described below.</li>
<li>Read or change game memory, inject code, or talk to Vanguard or the Riot Client's API.</li>
<li>Click, press a key, accept a match or lock an agent: <b>you do everything yourself</b>.</li>
<li>Store your Riot ID, your password or any account data.</li>
</ul>
<h3><span class="num">04 </span>NETWORK ACCESS: NEW AGENTS AND UPDATES</h3>
<p>Agent profiles and images are <b>included with the app</b>. On first launch, then at most once a week, it reads
the <b>public agent list</b> from <b>valorant-api.com</b> and downloads only agents released after this version.</p>
<p>At launch, then every 12 hours, it asks <b>GitHub</b> for the latest release of the app. When there is one,
the installed version downloads it, checks its SHA-256 against the one published with the release, and installs it
while VALORANT isn't running.</p>
<p>Nothing about you is sent (no capture, no ID, no setting), only the hosts needed are allowed during these
requests, and every other site stays blocked. Both can be turned off in <i>Advanced tools</i>.</p>
<h3 class="ok">05 WHAT IS STORED ON YOUR PC</h3>
<p>In <code>%APPDATA%\\{NOM_APP}</code>: your favorite agent, your settings and, if you calibrate,
256-bit fingerprints (a string of 0s and 1s, not an image), plus the images of any agent released after
this version.</p>
<p>You can turn detection off at any time with the switch or from the icon next to the clock.</p>
"""


class DialogueConfidentialite(QDialog):
    def __init__(self, parent: QWidget | None = None, activation: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle("Privacy — what detection does")
        self.setMinimumSize(560, 560)
        boite = QVBoxLayout(self)
        boite.setContentsMargins(22, 20, 22, 18)
        surtitre = QLabel("PRIVACY PROTOCOL")
        surtitre.setFont(theme.police(8.6, 800, titre=True, espacement=2.4))
        surtitre.setStyleSheet(f"color: {theme.ROUGE};")
        boite.addWidget(surtitre)
        titre = QLabel("SCREEN DETECTION: 100% LOCAL" if activation else "PRIVACY")
        titre.setFont(theme.police(19, 800, titre=True, espacement=1.2))
        boite.addWidget(titre)
        texte = QLabel(TEXTE_CONFIDENTIALITE)
        texte.setWordWrap(True)
        texte.setTextFormat(Qt.RichText)
        defile = QScrollArea()
        defile.setWidgetResizable(True)
        defile.setWidget(texte)
        boite.addWidget(defile, 1)
        boutons = QHBoxLayout()
        boutons.addStretch(1)
        if activation:
            annuler = BoutonTactique("Not now", "secondaire")
            annuler.clicked.connect(self.reject)
            activer = BoutonTactique("Turn on detection", "primaire")
            activer.clicked.connect(self.accept)
            activer.setDefault(True)
            boutons.addWidget(annuler)
            boutons.addWidget(activer)
        else:
            fermer = BoutonTactique("Close", "secondaire")
            fermer.clicked.connect(self.accept)
            boutons.addWidget(fermer)
        boite.addLayout(boutons)


def formater_analyse(a: Analyse, source: str = "") -> str:
    def etat(score: float) -> str:
        if score >= SEUIL_CONFIRME:
            return "strong"
        if score >= SEUIL_INCERTAIN:
            return "uncertain"
        return "none"

    lignes = [
        f"{time.strftime('%H:%M:%S')}  {source}".rstrip(),
        f"  Match found       {a.score_match:4.2f}  ({etat(a.score_match)})",
        f"  Agent select      {a.score_selection:4.2f}  ({etat(a.score_selection)})",
        f"  Queue             {a.score_file:4.2f}  ({etat(a.score_file)})",
        f"  Analysis time     {a.duree_ms:.0f} ms" + ("" if a.ocr_disponible else "  — text recognition unavailable"),
    ]
    if a.capture_noire:
        lignes.append("  ⚠ Black capture: switch VALORANT to Windowed Fullscreen.")
    if a.indices:
        lignes.append("  Clues:")
        lignes += [f"    • {i}" for i in a.indices]
    if a.textes:
        apercu = " | ".join(t for t in a.textes[:18])
        lignes.append(f"  Text read: {apercu}")
    return "\n".join(lignes)


class DialoguePortraits(QDialog):
    """Confirmation before the check for new agents (valorant-api.com)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from ..portraits import MENTION_RIOT

        self.setWindowTitle("Check for new agents")
        self.setMinimumWidth(520)
        boite = QVBoxLayout(self)
        boite.setContentsMargins(22, 20, 22, 18)
        boite.setSpacing(12)
        surtitre = QLabel("OPTIONAL CHECK")
        surtitre.setFont(theme.police(8.6, 800, titre=True, espacement=2.4))
        surtitre.setStyleSheet(f"color: {theme.ROUGE};")
        boite.addWidget(surtitre)
        titre = QLabel("CHECK FOR NEW AGENTS")
        titre.setFont(theme.police(17, 800, titre=True, espacement=1.2))
        boite.addWidget(titre)
        texte = QLabel(
            "Every agent available when this version was built is already included. The app will read the "
            "public agent list from <b>valorant-api.com</b> and download only agents released since then "
            "(profile and images, under 2 MB per agent), into your settings folder."
            "<br><br>Nothing about you is sent: no screenshot, no ID, no setting. "
            "Only valorant-api.com and media.valorant-api.com are allowed during the download, "
            "and access closes again right after."
        )
        texte.setWordWrap(True)
        texte.setTextFormat(Qt.RichText)
        boite.addWidget(texte)
        mention = QLabel(MENTION_RIOT)
        mention.setObjectName("faible")
        mention.setWordWrap(True)
        boite.addWidget(mention)
        boutons = QHBoxLayout()
        boutons.addStretch(1)
        annuler = BoutonTactique("Cancel", "secondaire")
        annuler.clicked.connect(self.reject)
        valider = BoutonTactique("Check now", "primaire")
        valider.clicked.connect(self.accept)
        boutons.addWidget(annuler)
        boutons.addWidget(valider)
        boite.addLayout(boutons)


class DialogueAvance(QDialog):
    LIBELLES = {"selection": "the agent select screen", "match_trouve": "the Match found screen"}

    def __init__(self, fenetre: "FenetrePrincipale") -> None:
        super().__init__(fenetre)
        self.f = fenetre
        self.setWindowTitle("Advanced tools")
        self.setMinimumSize(620, 560)
        self.resize(700, 820)
        self._compte_a_rebours = 0
        self._type_en_cours = ""
        self._minuteur = QTimer(self)
        self._minuteur.setInterval(1000)
        self._minuteur.timeout.connect(self._tic)

        exterieur = QVBoxLayout(self)
        exterieur.setContentsMargins(0, 0, 0, 14)
        defile = QScrollArea()
        defile.setWidgetResizable(True)
        defile.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        contenu = QWidget()
        defile.setWidget(contenu)
        exterieur.addWidget(defile, 1)
        racine = QVBoxLayout(contenu)
        racine.setContentsMargins(18, 18, 18, 6)
        racine.setSpacing(14)

        # ---- Calibration
        c1, b1 = carte("Optional calibration", "01")
        aide = QLabel(
            "If detection hesitates on your PC, teach it the screen. Click Learn and go back to VALORANT: "
            "5 seconds later, the app saves a 256-bit fingerprint (not an image). "
            "Repeat on 2 or 3 different maps for better reliability."
        )
        aide.setObjectName("aide")
        aide.setWordWrap(True)
        b1.addWidget(aide)
        grille = QGridLayout()
        grille.setHorizontalSpacing(10)
        self._compteurs: dict[str, QLabel] = {}
        self._boutons_apprendre: dict[str, QPushButton] = {}
        for ligne, (type_, nom) in enumerate((("selection", "Agent select"), ("match_trouve", "Match found"))):
            grille.addWidget(QLabel(nom), ligne, 0)
            compteur = QLabel()
            compteur.setObjectName("aide")
            self._compteurs[type_] = compteur
            grille.addWidget(compteur, ligne, 1)
            bouton = BoutonTactique("Learn", "primaire")
            bouton.clicked.connect(lambda _=False, t=type_: self._lancer_apprentissage(t))
            self._boutons_apprendre[type_] = bouton
            grille.addWidget(bouton, ligne, 2)
        grille.setColumnStretch(1, 1)
        b1.addLayout(grille)
        self._message_calibration = QLabel("")
        self._message_calibration.setWordWrap(True)
        b1.addWidget(self._message_calibration)
        effacer = BoutonTactique("Clear fingerprints", "danger")
        effacer.clicked.connect(self._effacer_empreintes)
        b1.addWidget(effacer, 0, Qt.AlignLeft)
        racine.addWidget(c1)

        # ---- Captured area
        c2, b2 = carte("Captured area", "02")
        self._radio_fenetre = QRadioButton("VALORANT window only (recommended)")
        self._radio_ecran = QRadioButton("Entire screen no.")
        groupe = QButtonGroup(self)
        groupe.addButton(self._radio_fenetre)
        groupe.addButton(self._radio_ecran)
        b2.addWidget(self._radio_fenetre)
        ligne_ecran = QHBoxLayout()
        ligne_ecran.addWidget(self._radio_ecran)
        self._numero = QSpinBox()
        self._numero.setRange(1, 8)
        self._numero.setFixedWidth(64)
        ligne_ecran.addWidget(self._numero)
        ligne_ecran.addStretch(1)
        b2.addLayout(ligne_ecran)
        alerte = QLabel(
            "Fallback mode if the window isn't recognized: everything shown on that screen is then analyzed "
            "(still locally, nothing saved)."
        )
        alerte.setObjectName("aide")
        alerte.setWordWrap(True)
        b2.addWidget(alerte)
        self._radio_fenetre.setChecked(self.f.reglages.mode_capture == "fenetre")
        self._radio_ecran.setChecked(self.f.reglages.mode_capture == "ecran")
        self._numero.setValue(self.f.reglages.numero_ecran)
        self._radio_fenetre.toggled.connect(self._changer_zone)
        self._numero.valueChanged.connect(self._changer_zone)
        racine.addWidget(c2)

        # ---- Diagnostics
        c3, b3 = carte("Test and diagnostics", "03")
        ligne_test = QHBoxLayout()
        tester = BoutonTactique("Analyze a screenshot…", "secondaire")
        tester.setToolTip("Analyzes an image from your disk, locally. The image is neither copied nor kept.")
        tester.clicked.connect(self._tester_fichier)
        ligne_test.addWidget(tester)
        ligne_test.addStretch(1)
        self._moteur = QLabel(f"Text engine: {self.f.service.moteur_nom}")
        self._moteur.setObjectName("faible")
        ligne_test.addWidget(self._moteur)
        b3.addLayout(ligne_test)
        self._journal = QPlainTextEdit()
        self._journal.setReadOnly(True)
        self._journal.setMinimumHeight(200)
        self._journal.setPlaceholderText(
            "Live analysis results show up here while detection is on "
            "(scores and text read only, never an image)."
        )
        b3.addWidget(self._journal)
        racine.addWidget(c3)

        # ---- Customization
        c4, b4 = carte("Customization", "04")
        grille_perso = QGridLayout()
        grille_perso.setHorizontalSpacing(10)
        grille_perso.setVerticalSpacing(8)
        for i, (texte, action) in enumerate((
            ("Edit keywords", self._ouvrir_mots_cles),
            ("Add agents", self._ouvrir_agents),
            ("Icons folder", lambda: self._ouvrir(dossier_icones())),
            ("Check for new agents", self.f.telecharger_portraits),
            ("Settings folder", lambda: self._ouvrir(dossier_config())),
        )):
            b = BoutonTactique(texte, "secondaire")
            b.clicked.connect(action)
            grille_perso.addWidget(b, i // 2, i % 2)
        b4.addLayout(grille_perso)
        self._int_portraits = Interrupteur(petit=True)
        self._int_portraits.definir(self.f.reglages.portraits_auto)
        self._int_portraits.toggled.connect(self.f.changer_portraits_auto)
        b4.addWidget(LigneReglage(
            "Automatic check for new agents",
            "Agent profiles and images are included with the app. Once a week, checks valorant-api.com for "
            "agents released since this version. Nothing about you is sent.",
            self._int_portraits,
        ))
        note = QLabel("Keyword and agent changes apply at the next launch.")
        note.setObjectName("faible")
        b4.addWidget(note)
        racine.addWidget(c4)

        # ---- Updates
        c5, b5 = carte("Updates", "05")
        ligne_maj = QHBoxLayout()
        verifier = BoutonTactique("Check for updates", "secondaire")
        verifier.clicked.connect(lambda: self.f.verifier_maj(manuel=True))
        ligne_maj.addWidget(verifier)
        ligne_maj.addStretch(1)
        installee = mise_a_jour.est_installee()
        version = QLabel(f"Version {__version__}" + ("" if installee else "  ·  portable copy"))
        version.setObjectName("faible")
        ligne_maj.addWidget(version)
        b5.addLayout(ligne_maj)
        self._int_maj = Interrupteur(petit=True)
        self._int_maj.definir(self.f.reglages.maj_verifier)
        self._int_maj.toggled.connect(self.f.changer_maj_verifier)
        b5.addWidget(LigneReglage(
            "Check for updates automatically",
            "At launch, then every 12 hours, asks GitHub for the latest release of the app. "
            "Nothing about you is sent.",
            self._int_maj,
        ))
        self._int_maj_auto = Interrupteur(petit=True)
        self._int_maj_auto.definir(self.f.reglages.maj_auto)
        self._int_maj_auto.toggled.connect(self.f.changer_maj_auto)
        ligne_auto = LigneReglage(
            "Install updates automatically",
            "Downloads the new installer, checks its SHA-256 against the one published with the release, "
            "then installs it and restarts the app, never while VALORANT is running. "
            "Off: the app only tells you a new version is out."
            if installee else
            "Only for the installed version: this portable copy can't replace itself, "
            "so it only tells you when a new version is out.",
            self._int_maj_auto,
        )
        ligne_auto.setEnabled(installee)
        b5.addWidget(ligne_auto)
        racine.addWidget(c5)

        racine.addStretch(1)
        fermer = BoutonTactique("Close", "secondaire")
        fermer.clicked.connect(self.close)
        bas = QHBoxLayout()
        bas.setContentsMargins(18, 0, 18, 0)
        bas.addStretch(1)
        bas.addWidget(fermer)
        exterieur.addLayout(bas)

        self.f.service.analyse_prete.connect(self._analyse_en_direct)
        self.f.service.resultat_fichier.connect(self._resultat_fichier)
        self.f.service.empreinte_apprise.connect(self._empreinte_apprise)
        self._maj_compteurs()

    # ------------------------------------------------------------ calibration
    def _maj_compteurs(self) -> None:
        for type_, etiquette in self._compteurs.items():
            n = len(self.f.reglages.empreintes.get(type_, []))
            etiquette.setText(f"{n}/{MAX_EMPREINTES} fingerprint{'s' if n != 1 else ''}")

    def _lancer_apprentissage(self, type_: str) -> None:
        self._type_en_cours = type_
        self._compte_a_rebours = 5
        for b in self._boutons_apprendre.values():
            b.setEnabled(False)
        self._message_calibration.setStyleSheet(f"color: {theme.ALERTE};")
        self._tic()
        self._minuteur.start()

    def _tic(self) -> None:
        if self._compte_a_rebours <= 0:
            self._minuteur.stop()
            self._message_calibration.setText("Capturing…")
            self.f.service.demander_empreinte(self._type_en_cours)
            return
        self._message_calibration.setText(
            f"Go back to VALORANT on {self.LIBELLES[self._type_en_cours]}: capture in {self._compte_a_rebours} s…"
        )
        self._compte_a_rebours -= 1

    def _empreinte_apprise(self, type_: str, hexa: str, message: str) -> None:
        for b in self._boutons_apprendre.values():
            b.setEnabled(True)
        if hexa:
            self.f.ajouter_empreinte(type_, hexa)
            self._message_calibration.setStyleSheet(f"color: {theme.SUCCES};")
        else:
            self._message_calibration.setStyleSheet(f"color: {theme.ROUGE};")
        self._message_calibration.setText(message)
        self._maj_compteurs()

    def _effacer_empreintes(self) -> None:
        self.f.effacer_empreintes()
        self._message_calibration.setStyleSheet(f"color: {theme.TEXTE_DOUX};")
        self._message_calibration.setText("Fingerprints cleared.")
        self._maj_compteurs()

    # ------------------------------------------------------------- area
    def _changer_zone(self) -> None:
        mode = "fenetre" if self._radio_fenetre.isChecked() else "ecran"
        self.f.changer_zone_capture(mode, self._numero.value())

    # -------------------------------------------------------- diagnostics
    def _ajouter(self, texte: str) -> None:
        self._journal.appendPlainText(texte + "\n")
        barre = self._journal.verticalScrollBar()
        barre.setValue(barre.maximum())
        if self._journal.blockCount() > 400:
            self._journal.clear()

    def _analyse_en_direct(self, analyse: Analyse) -> None:
        if self.isVisible():
            self._moteur.setText(f"Text engine: {self.f.service.moteur_nom}")
            self._ajouter(formater_analyse(analyse, "— live"))

    def _tester_fichier(self) -> None:
        chemin, _ = QFileDialog.getOpenFileName(
            self, "Choose a screenshot", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if chemin:
            self._ajouter(f"Analyzing {chemin}…")
            self.f.service.analyser_fichier(chemin)

    def _resultat_fichier(self, analyse: Analyse | None, erreur: str) -> None:
        if analyse is None:
            self._ajouter(erreur)
            return
        texte = formater_analyse(analyse, "— file")
        if analyse.score_selection >= SEUIL_CONFIRME:
            verdict = "Verdict: agent select recognized (confirmed if the screen stays visible for ~2 s)."
        elif analyse.score_selection >= SEUIL_INCERTAIN:
            verdict = "Verdict: Agent select not confirmed — no alert would be sent."
        elif analyse.score_match >= SEUIL_CONFIRME:
            verdict = "Verdict: Match found recognized."
        else:
            verdict = "Verdict: no screen recognized."
        self._ajouter(f"{texte}\n  {verdict}")

    # ---------------------------------------------------- customization
    @staticmethod
    def _ouvrir(chemin) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(chemin)))

    def _ouvrir_mots_cles(self) -> None:
        cible = dossier_config() / "mots_cles.json"
        if not cible.exists():
            shutil.copyfile(DOSSIER_DONNEES / "mots_cles.json", cible)
        self._ouvrir(cible)

    def _ouvrir_agents(self) -> None:
        cible = dossier_config() / "agents.json"
        if not cible.exists():
            cible.write_text(
                '{\n  "_help": "Add or edit agents in the agents list, following _example. '
                'Roles: Duelist, Initiator, Controller, Sentinel. retirer = names to hide.",\n'
                '  "_example": {"nom": "New agent", "role": "Initiator", "sigle": "NA", "couleur": "#4F8DFF"},\n'
                '  "agents": [],\n  "retirer": []\n}\n',
                encoding="utf-8",
            )
        self._ouvrir(cible)

    def closeEvent(self, evt) -> None:  # noqa: N802
        self._minuteur.stop()
        for b in self._boutons_apprendre.values():
            b.setEnabled(True)
        super().closeEvent(evt)
