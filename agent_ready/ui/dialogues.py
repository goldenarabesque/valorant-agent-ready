"""Fenêtres secondaires : confidentialité et outils avancés."""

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

from .. import NOM_APP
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
<h3><span class="num">01 </span>CE QUE L'APPLICATION REGARDE, ET QUAND</h3>
<ul>
<li>Seulement la <b>zone de la fenêtre VALORANT</b>, et seulement si : la détection est activée,
VALORANT est ouvert et, par défaut, <b>au premier plan</b>.</li>
<li>Environ <b>une image par seconde</b> (deux juste après « Match trouvé »), réduite à 960 pixels de large.</li>
<li>Après une sélection détectée, la détection se met en <b>veille</b> pendant la partie (réglable).</li>
</ul>
<h3><span class="num">02 </span>CE QU'ELLE CHERCHE</h3>
<ul>
<li>Les textes « MATCH FOUND », « LOCK IN » et leurs traductions, <b>à des endroits précis</b> de l'écran.</li>
<li>Quelques noms d'agents, et, si tu l'as calibrée, la structure de l'écran de sélection.</li>
</ul>
<h3 class="non">03 CE QU'ELLE NE FAIT JAMAIS</h3>
<ul>
<li><b>Enregistrer, envoyer ou partager une image.</b> Chaque capture est analysée en mémoire vive puis effacée.
Un garde réseau bloque toute connexion, à part le téléchargement des portraits décrit plus bas.</li>
<li>Lire ou modifier la mémoire du jeu, injecter du code, communiquer avec Vanguard ou l'API du client Riot.</li>
<li>Cliquer, appuyer sur une touche, accepter une partie ou verrouiller un agent : <b>tu fais tout toi-même</b>.</li>
<li>Enregistrer tes identifiants Riot, ton mot de passe ou des données de compte.</li>
</ul>
<h3><span class="num">04 </span>SEUL ACCÈS RÉSEAU : LES PORTRAITS DES AGENTS</h3>
<p>Au premier lancement, puis au plus une fois par semaine, l'application récupère les <b>images publiques des
agents</b> sur <b>valorant-api.com</b>. Rien te concernant n'est envoyé (ni capture, ni identifiant, ni réglage), et
tout autre site reste bloqué. Tu peux le désactiver : <i>Outils avancés &gt; Portraits des agents automatiques</i>.</p>
<h3 class="ok">05 CE QUI EST ENREGISTRÉ SUR TON PC</h3>
<p>Dans <code>%APPDATA%\\{NOM_APP}</code> : ton agent préféré, tes réglages et, si tu calibres,
des empreintes de 256 bits (une suite de 0 et de 1, pas une image), et les portraits si tu les as téléchargés.</p>
<p>Tu peux couper la détection à tout moment avec l'interrupteur ou depuis l'icône près de l'horloge.</p>
"""


class DialogueConfidentialite(QDialog):
    def __init__(self, parent: QWidget | None = None, activation: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle("Confidentialité — ce que fait la détection")
        self.setMinimumSize(560, 560)
        boite = QVBoxLayout(self)
        boite.setContentsMargins(22, 20, 22, 18)
        surtitre = QLabel("PROTOCOLE DE CONFIDENTIALITÉ")
        surtitre.setFont(theme.police(8.6, 800, titre=True, espacement=2.4))
        surtitre.setStyleSheet(f"color: {theme.ROUGE};")
        boite.addWidget(surtitre)
        titre = QLabel("DÉTECTION D'ÉCRAN : 100 % LOCALE" if activation else "CONFIDENTIALITÉ")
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
            annuler = BoutonTactique("Ne pas activer", "secondaire")
            annuler.clicked.connect(self.reject)
            activer = BoutonTactique("Activer la détection", "primaire")
            activer.clicked.connect(self.accept)
            activer.setDefault(True)
            boutons.addWidget(annuler)
            boutons.addWidget(activer)
        else:
            fermer = BoutonTactique("Fermer", "secondaire")
            fermer.clicked.connect(self.accept)
            boutons.addWidget(fermer)
        boite.addLayout(boutons)


def formater_analyse(a: Analyse, source: str = "") -> str:
    def etat(score: float) -> str:
        if score >= SEUIL_CONFIRME:
            return "fort"
        if score >= SEUIL_INCERTAIN:
            return "incertain"
        return "absent"

    lignes = [
        f"{time.strftime('%H:%M:%S')}  {source}".rstrip(),
        f"  Match trouvé      {a.score_match:4.2f}  ({etat(a.score_match)})",
        f"  Sélection agents  {a.score_selection:4.2f}  ({etat(a.score_selection)})",
        f"  File d'attente    {a.score_file:4.2f}  ({etat(a.score_file)})",
        f"  Durée d'analyse   {a.duree_ms:.0f} ms" + ("" if a.ocr_disponible else "  — lecture de texte indisponible"),
    ]
    if a.capture_noire:
        lignes.append("  ⚠ Capture noire : passe VALORANT en « Plein écran fenêtré ».")
    if a.indices:
        lignes.append("  Indices :")
        lignes += [f"    • {i}" for i in a.indices]
    if a.textes:
        apercu = " | ".join(t for t in a.textes[:18])
        lignes.append(f"  Textes lus : {apercu}")
    return "\n".join(lignes)


class DialoguePortraits(QDialog):
    """Confirmation avant le seul accès réseau de l'application."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from ..portraits import MENTION_RIOT

        self.setWindowTitle("Portraits officiels des agents")
        self.setMinimumWidth(520)
        boite = QVBoxLayout(self)
        boite.setContentsMargins(22, 20, 22, 18)
        boite.setSpacing(12)
        surtitre = QLabel("TÉLÉCHARGEMENT UNIQUE")
        surtitre.setFont(theme.police(8.6, 800, titre=True, espacement=2.4))
        surtitre.setStyleSheet(f"color: {theme.ROUGE};")
        boite.addWidget(surtitre)
        titre = QLabel("AFFICHER LES PORTRAITS DES AGENTS")
        titre.setFont(theme.police(17, 800, titre=True, espacement=1.2))
        boite.addWidget(titre)
        texte = QLabel(
            "L'application va télécharger, une seule fois, les images publiques des agents depuis "
            "<b>valorant-api.com</b> (environ 30 images, moins de 2 Mo), puis les ranger dans ton dossier de réglages."
            "<br><br>Rien te concernant n'est envoyé : ni capture d'écran, ni identifiant, ni réglage. "
            "Seuls valorant-api.com et media.valorant-api.com sont autorisés pendant le téléchargement, "
            "puis l'application redevient entièrement hors ligne."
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
        annuler = BoutonTactique("Annuler", "secondaire")
        annuler.clicked.connect(self.reject)
        valider = BoutonTactique("Télécharger", "primaire")
        valider.clicked.connect(self.accept)
        boutons.addWidget(annuler)
        boutons.addWidget(valider)
        boite.addLayout(boutons)


class DialogueAvance(QDialog):
    LIBELLES = {"selection": "l'écran de sélection des agents", "match_trouve": "l'écran « Match trouvé »"}

    def __init__(self, fenetre: "FenetrePrincipale") -> None:
        super().__init__(fenetre)
        self.f = fenetre
        self.setWindowTitle("Outils avancés")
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
        c1, b1 = carte("Calibration facultative", "01")
        aide = QLabel(
            "Si la détection hésite sur ton PC, apprends-lui l'écran. Clique sur « Apprendre », reviens dans "
            "VALORANT : 5 secondes plus tard, l'application enregistre une empreinte de 256 bits (pas d'image). "
            "Recommence sur 2 ou 3 cartes différentes pour plus de fiabilité."
        )
        aide.setObjectName("aide")
        aide.setWordWrap(True)
        b1.addWidget(aide)
        grille = QGridLayout()
        grille.setHorizontalSpacing(10)
        self._compteurs: dict[str, QLabel] = {}
        self._boutons_apprendre: dict[str, QPushButton] = {}
        for ligne, (type_, nom) in enumerate((("selection", "Sélection des agents"), ("match_trouve", "Match trouvé"))):
            grille.addWidget(QLabel(nom), ligne, 0)
            compteur = QLabel()
            compteur.setObjectName("aide")
            self._compteurs[type_] = compteur
            grille.addWidget(compteur, ligne, 1)
            bouton = BoutonTactique("Apprendre", "primaire")
            bouton.clicked.connect(lambda _=False, t=type_: self._lancer_apprentissage(t))
            self._boutons_apprendre[type_] = bouton
            grille.addWidget(bouton, ligne, 2)
        grille.setColumnStretch(1, 1)
        b1.addLayout(grille)
        self._message_calibration = QLabel("")
        self._message_calibration.setWordWrap(True)
        b1.addWidget(self._message_calibration)
        effacer = BoutonTactique("Effacer les empreintes", "danger")
        effacer.clicked.connect(self._effacer_empreintes)
        b1.addWidget(effacer, 0, Qt.AlignLeft)
        racine.addWidget(c1)

        # ---- Zone analysée
        c2, b2 = carte("Zone analysée", "02")
        self._radio_fenetre = QRadioButton("Fenêtre VALORANT uniquement (recommandé)")
        self._radio_ecran = QRadioButton("Écran entier n°")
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
            "Mode de secours si la fenêtre n'est pas reconnue : tout ce qui est affiché sur cet écran est alors "
            "analysé (toujours localement, sans rien enregistrer)."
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

        # ---- Diagnostic
        c3, b3 = carte("Test et diagnostic", "03")
        ligne_test = QHBoxLayout()
        tester = BoutonTactique("Analyser une capture…", "secondaire")
        tester.setToolTip("Analyse une image de ton disque, localement. L'image n'est ni copiée ni conservée.")
        tester.clicked.connect(self._tester_fichier)
        ligne_test.addWidget(tester)
        ligne_test.addStretch(1)
        self._moteur = QLabel(f"Lecture : {self.f.service.moteur_nom}")
        self._moteur.setObjectName("faible")
        ligne_test.addWidget(self._moteur)
        b3.addLayout(ligne_test)
        self._journal = QPlainTextEdit()
        self._journal.setReadOnly(True)
        self._journal.setMinimumHeight(200)
        self._journal.setPlaceholderText(
            "Les résultats des analyses en direct s'afficheront ici quand la détection est active "
            "(scores et textes lus uniquement, jamais d'image)."
        )
        b3.addWidget(self._journal)
        racine.addWidget(c3)

        # ---- Personnalisation
        c4, b4 = carte("Personnalisation", "04")
        grille_perso = QGridLayout()
        grille_perso.setHorizontalSpacing(10)
        grille_perso.setVerticalSpacing(8)
        for i, (texte, action) in enumerate((
            ("Modifier les mots-clés", self._ouvrir_mots_cles),
            ("Ajouter des agents", self._ouvrir_agents),
            ("Dossier des icônes", lambda: self._ouvrir(dossier_icones())),
            ("Mettre à jour les portraits", self.f.telecharger_portraits),
            ("Dossier des réglages", lambda: self._ouvrir(dossier_config())),
        )):
            b = BoutonTactique(texte, "secondaire")
            b.clicked.connect(action)
            grille_perso.addWidget(b, i // 2, i % 2)
        b4.addLayout(grille_perso)
        self._int_portraits = Interrupteur(petit=True)
        self._int_portraits.definir(self.f.reglages.portraits_auto)
        self._int_portraits.toggled.connect(self.f.changer_portraits_auto)
        b4.addWidget(LigneReglage(
            "Portraits des agents automatiques",
            "Télécharge les images publiques des agents au premier lancement, puis vérifie les nouveautés chaque "
            "semaine (valorant-api.com). Seul accès réseau de l'application ; aucune donnée te concernant n'est envoyée.",
            self._int_portraits,
        ))
        note = QLabel("Les mots-clés et agents modifiés sont pris en compte au prochain lancement.")
        note.setObjectName("faible")
        b4.addWidget(note)
        racine.addWidget(c4)

        racine.addStretch(1)
        fermer = BoutonTactique("Fermer", "secondaire")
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
            etiquette.setText(f"{n}/{MAX_EMPREINTES} empreinte{'s' if n > 1 else ''}")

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
            self._message_calibration.setText("Capture en cours…")
            self.f.service.demander_empreinte(self._type_en_cours)
            return
        self._message_calibration.setText(
            f"Reviens dans VALORANT sur {self.LIBELLES[self._type_en_cours]} : capture dans {self._compte_a_rebours} s…"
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
        self._message_calibration.setText("Empreintes effacées.")
        self._maj_compteurs()

    # ------------------------------------------------------------- zone
    def _changer_zone(self) -> None:
        mode = "fenetre" if self._radio_fenetre.isChecked() else "ecran"
        self.f.changer_zone_capture(mode, self._numero.value())

    # -------------------------------------------------------- diagnostic
    def _ajouter(self, texte: str) -> None:
        self._journal.appendPlainText(texte + "\n")
        barre = self._journal.verticalScrollBar()
        barre.setValue(barre.maximum())
        if self._journal.blockCount() > 400:
            self._journal.clear()

    def _analyse_en_direct(self, analyse: Analyse) -> None:
        if self.isVisible():
            self._moteur.setText(f"Lecture : {self.f.service.moteur_nom}")
            self._ajouter(formater_analyse(analyse, "— en direct"))

    def _tester_fichier(self) -> None:
        chemin, _ = QFileDialog.getOpenFileName(
            self, "Choisir une capture d'écran", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if chemin:
            self._ajouter(f"Analyse de {chemin} …")
            self.f.service.analyser_fichier(chemin)

    def _resultat_fichier(self, analyse: Analyse | None, erreur: str) -> None:
        if analyse is None:
            self._ajouter(erreur)
            return
        texte = formater_analyse(analyse, "— fichier")
        if analyse.score_selection >= SEUIL_CONFIRME:
            verdict = "Verdict : sélection reconnue (confirmée si l'écran reste visible ~2 s)."
        elif analyse.score_selection >= SEUIL_INCERTAIN:
            verdict = "Verdict : « Écran de sélection non confirmé » — aucune alerte ne serait envoyée."
        elif analyse.score_match >= SEUIL_CONFIRME:
            verdict = "Verdict : « Match trouvé » reconnu."
        else:
            verdict = "Verdict : aucun écran reconnu."
        self._ajouter(f"{texte}\n  {verdict}")

    # ---------------------------------------------------- personnalisation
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
                '{\n  "_aide": "Ajoute ou modifie des agents dans la liste agents, sur le modèle de _exemple. '
                'Rôles : Duelliste, Initiateur, Contrôleur, Sentinelle. retirer = noms à masquer.",\n'
                '  "_exemple": {"nom": "Nouvel agent", "role": "Initiateur", "sigle": "NA", "couleur": "#4F8DFF"},\n'
                '  "agents": [],\n  "retirer": []\n}\n',
                encoding="utf-8",
            )
        self._ouvrir(cible)

    def closeEvent(self, evt) -> None:  # noqa: N802
        self._minuteur.stop()
        for b in self._boutons_apprendre.values():
            b.setEnabled(True)
        super().closeEvent(evt)
