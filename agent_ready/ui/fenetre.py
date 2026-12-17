"""Fenêtre principale."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .. import NOM_APP, __version__, portraits
from ..agents import ROLES, ROLES_PLURIEL, Agent, trouver_agent
from ..config import COINS, MAX_EMPREINTES, VEILLES, Reglages
from ..detecteur import Regles
from ..service import ServiceDetection
from ..son import jouer_alerte
from . import theme
from .dialogues import DialogueAvance, DialogueConfidentialite, DialoguePortraits
from .fiche import FicheAgent
from .icones import icone_app, pixmap_agent, pixmap_app
from .widgets import (
    ApercuAgent,
    Balise,
    BoutonTactique,
    DelegueAgent,
    EtapesEtat,
    FondTactique,
    Interrupteur,
    Led,
    LigneReglage,
    carte,
    separateur,
)

LIBELLES_COINS = {
    "haut-droite": "En haut à droite",
    "haut-gauche": "En haut à gauche",
    "bas-droite": "En bas à droite",
    "bas-gauche": "En bas à gauche",
}

# code de statut -> (titre, couleur, étape active, incertain)
STATUTS = {
    "desactivee": ("Détection désactivée", theme.TEXTE_DOUX, -1, False),
    "initialisation": ("Préparation…", theme.INFO, 0, False),
    "jeu_absent": ("En attente", theme.INFO, 0, False),
    "jeu_masque": ("En attente", theme.INFO, 0, False),
    "attente": ("En attente", theme.INFO, 0, False),
    "veille": ("En veille", theme.TEXTE_DOUX, -1, False),
    "match": ("Match trouvé", theme.ALERTE, 1, False),
    "non_confirme": ("Écran de sélection non confirmé", theme.ALERTE, 2, True),
    "selection": ("Sélection détectée", theme.SUCCES, 2, False),
    "erreur": ("Détection en difficulté", theme.ROUGE, -1, False),
}


class TelechargementPortraits(QThread):
    """Télécharge les portraits dans un fil séparé (l'interface reste fluide)."""

    progression = Signal(int, int, str)
    fini = Signal(object, str)  # Resultat ou None, message d'erreur

    def __init__(self, agents_connus: set[str], parent=None) -> None:
        super().__init__(parent)
        self._agents_connus = agents_connus

    def run(self) -> None:
        try:
            resultat = portraits.telecharger(self._agents_connus, lambda i, n, nom: self.progression.emit(i, n, nom))
            self.fini.emit(resultat, "")
        except Exception as exc:  # noqa: BLE001 - message lisible pour l'utilisateur
            self.fini.emit(None, f"{type(exc).__name__} : {exc}")


class FenetrePrincipale(QMainWindow):
    def __init__(self, reglages: Reglages, agents: list[Agent], regles: Regles) -> None:
        super().__init__()
        self.reglages = reglages
        self.agents = agents
        self.service = ServiceDetection(regles, [a.nom for a in agents])
        self.fiche = FicheAgent()
        self.tray: QSystemTrayIcon | None = None
        self._avance: DialogueAvance | None = None
        self._quitter_demande = False
        self._statut = ("desactivee", "")
        self._telechargement: TelechargementPortraits | None = None
        self._telechargement_silencieux = False
        self._portraits_avant = 0

        self._minuteur_sauvegarde = QTimer(self)
        self._minuteur_sauvegarde.setSingleShot(True)
        self._minuteur_sauvegarde.setInterval(400)
        self._minuteur_sauvegarde.timeout.connect(self._enregistrer)

        if trouver_agent(agents, reglages.agent_prefere) is None and agents:
            reglages.agent_prefere = agents[0].nom

        self.setWindowTitle(NOM_APP)
        self.setWindowIcon(icone_app())
        self.resize(1040, 800)
        self.setMinimumSize(920, 640)
        self._construire()
        self._construire_zone_notification()
        self._appliquer_reglages()

        self.service.statut.connect(self._sur_statut)
        self.service.selection_ouverte.connect(self._sur_selection)

    # ================================================================ construction
    def _construire(self) -> None:
        racine = FondTactique()
        self.setCentralWidget(racine)
        boite = QVBoxLayout(racine)
        boite.setContentsMargins(24, 20, 24, 16)
        boite.setSpacing(16)

        # ---- en-tête
        entete = QHBoxLayout()
        entete.setSpacing(14)
        logo = QLabel()
        logo.setPixmap(pixmap_app(50))
        entete.addWidget(logo)
        titres = QVBoxLayout()
        titres.setSpacing(0)
        surtitre = QLabel("VALORANT  //  ASSISTANT DE SÉLECTION")
        surtitre.setFont(theme.police(8.6, 800, titre=True, espacement=2.4))
        surtitre.setStyleSheet(f"color: {theme.ROUGE};")
        titres.addWidget(surtitre)
        titre = QLabel("AGENT READY")
        titre.setFont(theme.police(25, 800, titre=True, espacement=1.5))
        titres.addWidget(titre)
        sous_titre = QLabel("Assistant informatif — c'est toi qui sélectionnes ton agent dans le jeu.")
        sous_titre.setObjectName("aide")
        titres.addWidget(sous_titre)
        entete.addLayout(titres)
        entete.addStretch(1)
        badge = Balise("100 % LOCAL", "AUCUNE CAPTURE N'EST ENVOYÉE")
        badge.setToolTip(
            "Les captures sont analysées en mémoire puis effacées, sans jamais quitter ton PC.\n"
            "Seul accès réseau : les portraits publics des agents (valorant-api.com), désactivable."
        )
        entete.addWidget(badge, 0, Qt.AlignVCenter)
        boite.addLayout(entete)

        corps = QHBoxLayout()
        corps.setSpacing(16)
        corps.addWidget(self._construire_colonne_agents(), 11)
        corps.addWidget(self._construire_colonne_reglages(), 10)
        boite.addLayout(corps, 1)

        # ---- pied de page
        pied = QHBoxLayout()
        lien_conf = QPushButton("CONFIDENTIALITÉ")
        lien_conf.setObjectName("lien")
        lien_conf.setCursor(Qt.PointingHandCursor)
        lien_conf.clicked.connect(lambda: DialogueConfidentialite(self).exec())
        pied.addWidget(lien_conf)
        lien_avance = QPushButton("OUTILS AVANCÉS")
        lien_avance.setObjectName("lien")
        lien_avance.setCursor(Qt.PointingHandCursor)
        lien_avance.clicked.connect(self._ouvrir_avance)
        pied.addWidget(lien_avance)
        version = QLabel(f"V{__version__}  ·  PROJET NON OFFICIEL")
        version.setToolTip(portraits.MENTION_RIOT)
        version.setFont(theme.police(7.8, 600, titre=True, espacement=1.0))
        version.setObjectName("faible")
        pied.addWidget(version)
        pied.addStretch(1)
        tester = BoutonTactique("Tester l'alerte", "secondaire")
        tester.setToolTip("Affiche un aperçu de la notification, de la fiche et du son.")
        tester.clicked.connect(lambda: self._alerter(apercu=True))
        pied.addWidget(tester)
        quitter = BoutonTactique("Quitter complètement", "danger")
        quitter.setToolTip("Arrête la détection et ferme l'application (y compris l'icône près de l'horloge).")
        quitter.clicked.connect(self.quitter)
        pied.addWidget(quitter)
        boite.addLayout(pied)

    def _construire_colonne_agents(self) -> QWidget:
        cadre, b = carte("Ton agent préféré", "01")
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("Rechercher un agent…")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self._filtrer)
        b.addWidget(self.recherche)

        puces = QHBoxLayout()
        puces.setSpacing(0)
        self.groupe_roles = QButtonGroup(self)
        self.groupe_roles.setExclusive(True)
        for i, (code, libelle) in enumerate([("", "Tous")] + [(r, ROLES_PLURIEL[r]) for r in ROLES]):
            bouton = QPushButton(libelle.upper())
            bouton.setObjectName("onglet")
            bouton.setCheckable(True)
            bouton.setCursor(Qt.PointingHandCursor)
            bouton.setProperty("role", code)
            bouton.setChecked(i == 0)
            self.groupe_roles.addButton(bouton)
            puces.addWidget(bouton)
        puces.addStretch(1)
        self.groupe_roles.buttonClicked.connect(lambda _b: self._filtrer())
        b.addLayout(puces)

        self.liste = QListWidget()
        self.liste.setViewMode(QListView.IconMode)
        self.liste.setIconSize(QSize(56, 56))
        self.liste.setGridSize(QSize(94, 100))
        self.liste.setItemDelegate(DelegueAgent({a.cle: a for a in self.agents}, self.liste))
        self.liste.setMouseTracking(True)
        self.liste.setResizeMode(QListView.Adjust)
        self.liste.setMovement(QListView.Static)
        self.liste.setUniformItemSizes(True)
        self.liste.setWordWrap(True)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        ratio = self.devicePixelRatioF() or 1.0
        for a in self.agents:
            item = QListWidgetItem(QIcon(pixmap_agent(a, 54, max(ratio, 2.0))), a.nom)
            item.setData(Qt.UserRole, a.cle)
            item.setToolTip(f"{a.nom} — {a.role}")
            item.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
            item.setSizeHint(DelegueAgent.TAILLE)
            self.liste.addItem(item)
        self.liste.currentItemChanged.connect(self._sur_agent_choisi)
        b.addWidget(self.liste, 1)

        # Bandeau : portraits officiels non installés
        self.bandeau_portraits = QWidget()
        ligne_bp = QHBoxLayout(self.bandeau_portraits)
        ligne_bp.setContentsMargins(0, 0, 0, 0)
        ligne_bp.setSpacing(10)
        self.lbl_portraits = QLabel("Portraits officiels des agents non installés.")
        self.lbl_portraits.setObjectName("aide")
        self.lbl_portraits.setWordWrap(True)
        ligne_bp.addWidget(self.lbl_portraits, 1)
        self.btn_portraits = BoutonTactique("Afficher les portraits", "primaire")
        self.btn_portraits.clicked.connect(self.telecharger_portraits)
        ligne_bp.addWidget(self.btn_portraits)
        self.bandeau_portraits.setVisible(portraits.portraits_installes() == 0 and not self.reglages.portraits_auto)
        b.addWidget(self.bandeau_portraits)

        self.apercu = ApercuAgent()
        b.addWidget(self.apercu)
        return cadre

    def _construire_colonne_reglages(self) -> QWidget:
        conteneur = QWidget()
        colonne = QVBoxLayout(conteneur)
        colonne.setContentsMargins(0, 0, 8, 0)
        colonne.setSpacing(14)

        # ---- état
        c, b = carte("État de la détection", "02")
        ligne_etat = QHBoxLayout()
        ligne_etat.setSpacing(10)
        self.led = Led(10)
        ligne_etat.addWidget(self.led, 0, Qt.AlignVCenter)
        self.lbl_etat = QLabel()
        self.lbl_etat.setFont(theme.police(19, 800, titre=True, espacement=1.2))
        ligne_etat.addWidget(self.lbl_etat, 1)
        b.addLayout(ligne_etat)
        self.lbl_detail = QLabel()
        self.lbl_detail.setObjectName("aide")
        self.lbl_detail.setWordWrap(True)
        b.addWidget(self.lbl_detail)
        self.etapes = EtapesEtat()
        b.addWidget(self.etapes)
        self.btn_reprendre = BoutonTactique("Reprendre maintenant", "primaire")
        self.btn_reprendre.clicked.connect(self.service.reprendre)
        self.btn_reprendre.hide()
        b.addWidget(self.btn_reprendre, 0, Qt.AlignLeft)
        colonne.addWidget(c)

        # ---- détection
        c, b = carte("Détection", "03")
        self.int_detection = Interrupteur()
        self.int_detection.toggled.connect(self._basculer_detection)
        b.addWidget(LigneReglage(
            "Détection d'écran",
            "Analyse locale de la fenêtre VALORANT, environ une fois par seconde.",
            self.int_detection,
        ))
        b.addWidget(separateur())
        self.int_premier_plan = Interrupteur(petit=True)
        self.int_premier_plan.toggled.connect(self._changer_premier_plan)
        b.addWidget(LigneReglage(
            "Seulement si VALORANT est au premier plan",
            "Rien n'est capturé quand tu es sur une autre fenêtre. Désactive-le si le jeu est sur un 2e écran.",
            self.int_premier_plan,
        ))
        self.combo_veille = QComboBox()
        for minutes in VEILLES:
            self.combo_veille.addItem("Aucune" if minutes == 0 else f"{minutes} min", minutes)
        self.combo_veille.currentIndexChanged.connect(self._changer_veille)
        b.addWidget(LigneReglage(
            "Veille après la sélection",
            "Pause pendant la partie pour laisser le processeur au jeu.",
            self.combo_veille,
        ))
        colonne.addWidget(c)

        # ---- alertes
        c, b = carte("Alertes", "04")
        self.int_notifications = Interrupteur()
        self.int_notifications.toggled.connect(self._changer_notifications)
        b.addWidget(LigneReglage(
            "Afficher les notifications",
            "Quand la sélection des agents est confirmée (une seule fois par sélection).",
            self.int_notifications,
        ))
        b.addWidget(separateur())
        self.int_windows = Interrupteur(petit=True)
        self.int_windows.toggled.connect(lambda v: self._changer("notif_windows", v))
        self.ligne_windows = LigneReglage("Notification Windows", "", self.int_windows, retrait=6)
        b.addWidget(self.ligne_windows)

        self.int_fiche = Interrupteur(petit=True)
        self.int_fiche.toggled.connect(self._changer_fiche)
        self.combo_coin = QComboBox()
        for code in COINS:
            self.combo_coin.addItem(LIBELLES_COINS[code], code)
        self.combo_coin.currentIndexChanged.connect(
            lambda _i: self._changer("coin_fiche", self.combo_coin.currentData())
        )
        groupe_fiche = QWidget()
        ligne_fiche = QHBoxLayout(groupe_fiche)
        ligne_fiche.setContentsMargins(0, 0, 0, 0)
        ligne_fiche.setSpacing(10)
        ligne_fiche.addWidget(self.combo_coin)
        ligne_fiche.addWidget(self.int_fiche)
        self.ligne_fiche = LigneReglage(
            "Fiche de l'agent", "Petite, ne prend pas le focus, laisse passer les clics.", groupe_fiche, retrait=6
        )
        b.addWidget(self.ligne_fiche)

        self.int_son = Interrupteur(petit=True)
        self.int_son.toggled.connect(lambda v: self._changer("son", v))
        self.ligne_son = LigneReglage("Son discret", "", self.int_son, retrait=6)
        b.addWidget(self.ligne_son)
        colonne.addWidget(c)

        # ---- fenêtre
        c, b = carte("Comportement de la fenêtre", "05")
        self.radio_normale = QRadioButton("Ouverte normalement")
        self.radio_reduite = QRadioButton("Réduite dans la barre des tâches")
        groupe = QButtonGroup(self)
        groupe.addButton(self.radio_normale)
        groupe.addButton(self.radio_reduite)
        for radio, aide in (
            (self.radio_normale, "S'affiche au lancement. Le bouton ✕ ferme l'application."),
            (self.radio_reduite, "Démarre réduite. Le bouton ✕ la réduit et la détection continue."),
        ):
            b.addWidget(radio)
            texte = QLabel(aide)
            texte.setObjectName("aide")
            texte.setContentsMargins(27, 0, 0, 2)
            b.addWidget(texte)
        self.radio_normale.toggled.connect(self._changer_fenetre)
        colonne.addWidget(c)
        colonne.addStretch(1)

        defile = QScrollArea()
        defile.setWidgetResizable(True)
        defile.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        defile.setWidget(conteneur)
        return defile

    def _construire_zone_notification(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(icone_app(), self)
        self.tray.setToolTip(NOM_APP)
        menu = QMenu(self)
        afficher = QAction("Afficher la fenêtre", self)
        afficher.triggered.connect(self.afficher_premier_plan)
        menu.addAction(afficher)
        menu.addSeparator()
        self.action_detection = QAction("Détection d'écran", self, checkable=True)
        self.action_detection.triggered.connect(self._detection_depuis_menu)
        menu.addAction(self.action_detection)
        self.action_notifications = QAction("Notifications", self, checkable=True)
        self.action_notifications.triggered.connect(self.int_notifications.setChecked)
        menu.addAction(self.action_notifications)
        menu.addSeparator()
        quitter = QAction("Quitter complètement", self)
        quitter.triggered.connect(self.quitter)
        menu.addAction(quitter)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._sur_clic_tray)
        self.tray.show()

    # ================================================================ réglages
    def _appliquer_reglages(self) -> None:
        r = self.reglages
        self.int_detection.definir(r.detection_active)
        self.int_premier_plan.definir(r.exiger_premier_plan)
        self.int_premier_plan.setEnabled(r.mode_capture == "fenetre")
        self.combo_veille.blockSignals(True)
        self.combo_veille.setCurrentIndex(max(0, self.combo_veille.findData(r.veille_minutes)))
        self.combo_veille.blockSignals(False)
        self.int_notifications.definir(r.notifications)
        self.int_windows.definir(r.notif_windows)
        self.int_fiche.definir(r.fiche_agent)
        self.int_son.definir(r.son)
        self.combo_coin.blockSignals(True)
        self.combo_coin.setCurrentIndex(max(0, self.combo_coin.findData(r.coin_fiche)))
        self.combo_coin.blockSignals(False)
        self.radio_normale.blockSignals(True)
        self.radio_normale.setChecked(r.fenetre == "normale")
        self.radio_reduite.setChecked(r.fenetre == "reduite")
        self.radio_normale.blockSignals(False)
        self._maj_sous_options()
        agent = self.agent_courant()
        for i in range(self.liste.count()):
            if agent and self.liste.item(i).data(Qt.UserRole) == agent.cle:
                self.liste.blockSignals(True)
                self.liste.setCurrentRow(i)
                self.liste.blockSignals(False)
                self.liste.scrollToItem(self.liste.item(i))
        self.apercu.definir(agent)
        if self.tray:
            self.action_detection.setChecked(r.detection_active)
            self.action_notifications.setChecked(r.notifications)
            self.tray.setVisible(True)
        self._sur_statut(*self._statut)

    def _maj_sous_options(self) -> None:
        actif = self.reglages.notifications
        for ligne in (self.ligne_windows, self.ligne_fiche, self.ligne_son):
            ligne.setEnabled(actif)
        self.combo_coin.setEnabled(actif and self.reglages.fiche_agent)
        self.ligne_windows.setVisible(self.tray is not None)

    def _planifier_sauvegarde(self) -> None:
        self._minuteur_sauvegarde.start()

    def _enregistrer(self) -> None:
        try:
            self.reglages.enregistrer()
        except OSError as exc:
            self.lbl_detail.setText(f"Impossible d'enregistrer les réglages : {exc}")

    def _changer(self, nom: str, valeur) -> None:
        setattr(self.reglages, nom, valeur)
        self._planifier_sauvegarde()

    def _config_service(self) -> dict:
        r = self.reglages
        return dict(
            actif=r.detection_active,
            mode_capture=r.mode_capture,
            numero_ecran=r.numero_ecran,
            exiger_premier_plan=r.exiger_premier_plan,
            veille_minutes=r.veille_minutes,
        )

    # ================================================================ démarrage / arrêt
    def demarrer(self) -> None:
        self.service.configurer(**self._config_service())
        self.service.definir_empreintes(self.reglages.empreintes)
        self.service.start()
        if self.reglages.fenetre == "reduite":
            self.showMinimized()
        else:
            self.show()
        self.liste.setFocus()
        QTimer.singleShot(1200, self._portraits_au_demarrage)

    def _portraits_au_demarrage(self) -> None:
        installes = portraits.portraits_installes()
        if portraits.doit_telecharger(self.reglages.portraits_auto, installes, self.reglages.portraits_maj):
            # Premier lancement : on montre la progression. Mise à jour hebdomadaire : en silence.
            self._lancer_telechargement(silencieux=installes > 0)

    def afficher_premier_plan(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def quitter(self) -> None:
        self._quitter_demande = True
        self._minuteur_sauvegarde.stop()
        self._enregistrer()
        self.service.arreter()
        self.fiche.close()
        if self.tray:
            self.tray.hide()
        QApplication.quit()

    def closeEvent(self, evt: QCloseEvent) -> None:  # noqa: N802
        if self._quitter_demande:
            evt.accept()
            return
        evt.ignore()
        if self.reglages.fenetre == "reduite":
            self.showMinimized()
        else:
            self.quitter()

    # ================================================================ réactions
    def agent_courant(self) -> Agent | None:
        return trouver_agent(self.agents, self.reglages.agent_prefere)

    def _filtrer(self) -> None:
        texte = self.recherche.text().strip().lower()
        bouton = self.groupe_roles.checkedButton()
        role = bouton.property("role") if bouton else ""
        for i in range(self.liste.count()):
            item = self.liste.item(i)
            agent = next(a for a in self.agents if a.cle == item.data(Qt.UserRole))
            visible = (not role or agent.role == role) and (not texte or texte in agent.nom.lower())
            item.setHidden(not visible)

    def _sur_agent_choisi(self, item: QListWidgetItem | None, _ancien) -> None:
        if item is None:
            return
        agent = next((a for a in self.agents if a.cle == item.data(Qt.UserRole)), None)
        if agent is None:
            return
        self.reglages.agent_prefere = agent.nom
        self.apercu.definir(agent)
        self._planifier_sauvegarde()
        if self._statut[0] == "selection":
            self._sur_statut(*self._statut)

    def _basculer_detection(self, actif: bool) -> None:
        if actif and not self.reglages.confidentialite_acceptee:
            if not self.isVisible() or self.isMinimized():
                self.afficher_premier_plan()
            if DialogueConfidentialite(self, activation=True).exec() != QDialog.Accepted:
                self.int_detection.definir(False)
                if self.tray:
                    self.action_detection.setChecked(False)
                return
            self.reglages.confidentialite_acceptee = True
        self.reglages.detection_active = actif
        if self.tray:
            self.action_detection.setChecked(actif)
        self.service.configurer(actif=actif)
        self._planifier_sauvegarde()

    def _detection_depuis_menu(self, actif: bool) -> None:
        self.int_detection.setChecked(actif)

    def _changer_premier_plan(self, valeur: bool) -> None:
        self._changer("exiger_premier_plan", valeur)
        self.service.configurer(exiger_premier_plan=valeur)

    def _changer_veille(self, _index: int) -> None:
        minutes = int(self.combo_veille.currentData())
        self._changer("veille_minutes", minutes)
        self.service.configurer(veille_minutes=minutes)

    def _changer_notifications(self, actif: bool) -> None:
        self._changer("notifications", actif)
        if self.tray:
            self.action_notifications.setChecked(actif)
        self._maj_sous_options()

    def _changer_fiche(self, actif: bool) -> None:
        self._changer("fiche_agent", actif)
        self._maj_sous_options()

    def _changer_fenetre(self, _coche: bool) -> None:
        self._changer("fenetre", "normale" if self.radio_normale.isChecked() else "reduite")

    def changer_zone_capture(self, mode: str, numero: int) -> None:
        self.reglages.mode_capture = mode
        self.reglages.numero_ecran = numero
        self.int_premier_plan.setEnabled(mode == "fenetre")
        self.service.configurer(mode_capture=mode, numero_ecran=numero)
        self._planifier_sauvegarde()

    def ajouter_empreinte(self, type_: str, hexa: str) -> None:
        liste = self.reglages.empreintes.setdefault(type_, [])
        liste.append(hexa)
        del liste[:-MAX_EMPREINTES]
        self.service.definir_empreintes(self.reglages.empreintes)
        self._planifier_sauvegarde()

    def effacer_empreintes(self) -> None:
        self.reglages.empreintes = {t: [] for t in self.reglages.empreintes}
        self.service.definir_empreintes(self.reglages.empreintes)
        self._planifier_sauvegarde()

    def telecharger_portraits(self) -> None:
        """Téléchargement manuel (bouton). Confirmation seulement si le mode automatique est coupé."""
        if self._telechargement is not None and self._telechargement.isRunning():
            return
        if not self.reglages.portraits_auto and DialoguePortraits(self).exec() != QDialog.Accepted:
            return
        self._lancer_telechargement(silencieux=False)

    def changer_portraits_auto(self, actif: bool) -> None:
        self._changer("portraits_auto", actif)
        if actif and portraits.portraits_installes() == 0:
            self._lancer_telechargement(silencieux=False)

    def _lancer_telechargement(self, silencieux: bool) -> None:
        if self._telechargement is not None and self._telechargement.isRunning():
            return
        self._telechargement_silencieux = silencieux
        self._portraits_avant = portraits.portraits_installes()
        if not silencieux:
            self.bandeau_portraits.show()
            self.btn_portraits.hide()
            self.lbl_portraits.setText("Installation des portraits des agents…")
        self._telechargement = TelechargementPortraits({a.cle for a in self.agents}, self)
        if not silencieux:
            self._telechargement.progression.connect(
                lambda i, n, nom: self.lbl_portraits.setText(f"Installation des portraits des agents — {i}/{n}")
            )
        self._telechargement.fini.connect(self._portraits_termines)
        self._telechargement.start()

    def _portraits_termines(self, resultat, erreur: str) -> None:
        silencieux = self._telechargement_silencieux
        if resultat is None or resultat.telecharges == 0:
            if silencieux and portraits.portraits_installes() > 0:
                return  # mise à jour ratée (hors ligne ?) : les portraits actuels restent
            self.btn_portraits.setText("Réessayer")
            self.btn_portraits.show()
            self.bandeau_portraits.show()
            self.lbl_portraits.setText(
                "Portraits non installés : pas de connexion à valorant-api.com. Les icônes à initiales restent affichées."
            )
            return
        self.reglages.portraits_maj = date.today().isoformat()
        self._planifier_sauvegarde()
        pixmap_agent.cache_clear()
        self.liste.viewport().update()
        self.apercu.update()
        premiere_fois = self._portraits_avant == 0
        if resultat.nouveaux_agents:
            self.bandeau_portraits.show()
            self.btn_portraits.hide()
            self.lbl_portraits.setText(
                f"Nouveaux agents disponibles au prochain lancement : {', '.join(resultat.nouveaux_agents)}."
            )
        elif not silencieux:
            self.lbl_portraits.setText(f"{resultat.telecharges} portraits installés.")
            QTimer.singleShot(3500, self.bandeau_portraits.hide)
        if premiere_fois and self.tray and self.reglages.notifications:
            self.tray.showMessage(NOM_APP, "Portraits des agents installés.", icone_app(), 3000)

    def _ouvrir_avance(self) -> None:
        if self._avance is None:
            self._avance = DialogueAvance(self)
        self._avance.show()
        self._avance.raise_()
        self._avance.activateWindow()

    def _sur_clic_tray(self, raison) -> None:
        if raison in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.isVisible() and not self.isMinimized() and self.isActiveWindow():
                self.showMinimized()
            else:
                self.afficher_premier_plan()

    # ================================================================ statut et alertes
    def _sur_statut(self, code: str, detail: str) -> None:
        self._statut = (code, detail)
        titre, couleur, etape, incertain = STATUTS.get(code, STATUTS["attente"])
        if code == "selection":
            agent = self.agent_courant()
            if agent:
                detail = f"Ton agent préféré : {agent.nom}. Sélectionne-le toi-même dans VALORANT."
        self.lbl_etat.setText(titre.upper())
        self.lbl_etat.setStyleSheet(f"color: {couleur};")
        self.led.definir(couleur)
        self.lbl_detail.setText(detail)
        self.etapes.definir(etape, incertain)
        self.btn_reprendre.setVisible(code == "veille")
        if self.tray:
            self.tray.setToolTip(f"{NOM_APP} — {titre}")

    def _sur_selection(self) -> None:
        self._alerter(apercu=False)

    def _alerter(self, apercu: bool) -> None:
        agent = self.agent_courant()
        if agent is None:
            return
        r = self.reglages
        if not r.notifications:
            if apercu:
                self.lbl_detail.setText("Les notifications sont désactivées : active-les pour voir l'aperçu.")
            return
        message = f"Sélection ouverte — ton agent préféré est {agent.nom}"
        if r.notif_windows and self.tray:
            titre = "Aperçu de l'alerte" if apercu else NOM_APP
            self.tray.showMessage(titre, message, QIcon(pixmap_agent(agent, 64, 2.0)), 6000)
        if r.fiche_agent:
            self.fiche.afficher(agent, r.coin_fiche, titre="APERÇU DE L'ALERTE" if apercu else "SÉLECTION OUVERTE")
        if r.son:
            jouer_alerte()
