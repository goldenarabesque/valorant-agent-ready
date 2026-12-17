"""Main window."""

from __future__ import annotations

from datetime import date, datetime

from PySide6.QtCore import QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QCloseEvent, QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QDialog,
    QFrame,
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

from .. import NOM_APP, __version__, mise_a_jour, portraits, profils
from ..agents import ROLES, ROLES_PLURIEL, Agent, trouver_agent
from ..capture import trouver_fenetre_valorant
from ..config import COINS, MAX_EMPREINTES, VEILLES, Reglages
from ..detecteur import Regles
from ..service import ServiceDetection
from ..son import jouer_alerte
from . import banniere, theme
from .dialogues import DialogueAvance, DialogueConfidentialite, DialoguePortraits
from .fiche import FicheAgent
from .icones import icone_app, pixmap_agent, pixmap_app
from .profil import DialogueProfil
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
    "haut-droite": "Top right",
    "haut-gauche": "Top left",
    "bas-droite": "Bottom right",
    "bas-gauche": "Bottom left",
}

# status code -> (title, color, active step, uncertain)
STATUTS = {
    "desactivee": ("Detection off", theme.TEXTE_DOUX, -1, False),
    "initialisation": ("Starting…", theme.INFO, 0, False),
    "jeu_absent": ("En attente", theme.INFO, 0, False),
    "jeu_masque": ("En attente", theme.INFO, 0, False),
    "attente": ("En attente", theme.INFO, 0, False),
    "veille": ("Sleeping", theme.TEXTE_DOUX, -1, False),
    "match": ("Match found", theme.ALERTE, 1, False),
    "non_confirme": ("Agent select not confirmed", theme.ALERTE, 2, True),
    "selection": ("Agent select detected", theme.SUCCES, 2, False),
    "erreur": ("Detection issue", theme.ROUGE, -1, False),
}


class TelechargementPortraits(QThread):
    """Downloads the portraits on a separate thread (keeps the UI responsive)."""

    progression = Signal(int, int, str)
    fini = Signal(object, str)  # Resultat or None, error message

    def __init__(self, agents_connus: set[str], parent=None) -> None:
        super().__init__(parent)
        self._agents_connus = agents_connus

    def run(self) -> None:
        try:
            resultat = portraits.telecharger(self._agents_connus, lambda i, n, nom: self.progression.emit(i, n, nom))
            self.fini.emit(resultat, "")
        except Exception as exc:  # noqa: BLE001 - readable message for the user
            self.fini.emit(None, f"{type(exc).__name__}: {exc}")


class VerificationMaj(QThread):
    """Asks GitHub for the latest release, on a separate thread."""

    fini = Signal(object, str)  # Version or None, error message

    def run(self) -> None:
        try:
            self.fini.emit(mise_a_jour.chercher(), "")
        except Exception as exc:  # noqa: BLE001 - offline, GitHub down…
            self.fini.emit(None, f"{type(exc).__name__}: {exc}")


class TelechargementMaj(QThread):
    """Downloads the new installer and checks its SHA-256, on a separate thread."""

    progression = Signal(int, int)
    fini = Signal(object, str)  # Path or None, error message

    def __init__(self, version, parent=None) -> None:
        super().__init__(parent)
        self._version = version

    def run(self) -> None:
        try:
            chemin = mise_a_jour.telecharger(self._version, progression=lambda r, t: self.progression.emit(r, t))
            self.fini.emit(chemin, "")
        except Exception as exc:  # noqa: BLE001 - readable message for the user
            self.fini.emit(None, f"{type(exc).__name__}: {exc}")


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
        self._verif_maj: VerificationMaj | None = None
        self._verif_maj_manuelle = False
        self._dl_maj: TelechargementMaj | None = None
        self._maj_dispo: mise_a_jour.Version | None = None
        self._installeur_pret = None
        self._maj_signalee = ""
        self._minuteur_maj = QTimer(self)
        self._minuteur_maj.setInterval(30 * 60 * 1000)   # is a check due? (every 12 hours)
        self._minuteur_maj.timeout.connect(self._verifier_maj_si_besoin)
        self._attente_jeu = QTimer(self)
        self._attente_jeu.setInterval(60 * 1000)         # downloaded update waiting for VALORANT to close
        self._attente_jeu.timeout.connect(self._installer_si_possible)

        self._minuteur_sauvegarde = QTimer(self)
        self._minuteur_sauvegarde.setSingleShot(True)
        self._minuteur_sauvegarde.setInterval(400)
        self._minuteur_sauvegarde.timeout.connect(self._enregistrer)

        if trouver_agent(agents, reglages.agent_prefere) is None and agents:
            reglages.agent_prefere = agents[0].nom

        self.setWindowTitle(NOM_APP)
        self.setWindowIcon(icone_app())
        self.resize(1080, 840)
        self.setMinimumSize(920, 640)
        self._construire()
        self._construire_zone_notification()
        self._appliquer_reglages()

        self.service.statut.connect(self._sur_statut)
        self.service.selection_ouverte.connect(self._sur_selection)

    # ================================================================ layout
    def _construire(self) -> None:
        racine = FondTactique()
        self.setCentralWidget(racine)
        boite = QVBoxLayout(racine)
        boite.setContentsMargins(26, 22, 26, 18)
        boite.setSpacing(18)

        # ---- header
        entete = QHBoxLayout()
        entete.setSpacing(14)
        logo = QLabel()
        logo.setPixmap(pixmap_app(54))
        entete.addWidget(logo)
        titres = QVBoxLayout()
        titres.setSpacing(0)
        surtitre = QLabel("VALORANT  ·  AGENT SELECT ASSISTANT")
        surtitre.setFont(theme.police(8.4, 700, titre=True, espacement=1.6))
        surtitre.setStyleSheet(f"color: {theme.ROUGE};")
        titres.addWidget(surtitre)
        titre = QLabel("Agent Ready")
        titre.setFont(theme.police(26, 800, titre=True, espacement=-0.6))
        titres.addWidget(titre)
        sous_titre = QLabel("Informational assistant — you always pick your agent yourself in the game.")
        sous_titre.setObjectName("aide")
        titres.addWidget(sous_titre)
        entete.addLayout(titres)
        entete.addStretch(1)
        badge = Balise("100% LOCAL", "NO CAPTURE EVER LEAVES YOUR PC")
        badge.setToolTip(
            "Captures are analyzed in memory and discarded; they never leave your PC.\n"
            "Network access: the weekly check for new agents (valorant-api.com) and the update check\n"
            "(GitHub). Nothing about you is sent, and both can be turned off in Advanced tools."
        )
        entete.addWidget(badge, 0, Qt.AlignVCenter)
        boite.addLayout(entete)

        # ---- update strip (hidden until there is something to say)
        self.bandeau_maj = QFrame()
        self.bandeau_maj.setObjectName("bandeauMaj")
        ligne_maj = QHBoxLayout(self.bandeau_maj)
        ligne_maj.setContentsMargins(14, 8, 10, 8)
        ligne_maj.setSpacing(10)
        self.led_maj = Led(6)
        self.led_maj.definir(theme.VERT)
        ligne_maj.addWidget(self.led_maj, 0, Qt.AlignVCenter)
        self.lbl_maj = QLabel("")
        self.lbl_maj.setWordWrap(True)
        ligne_maj.addWidget(self.lbl_maj, 1)
        self.btn_maj_notes = QPushButton("What's new")
        self.btn_maj_notes.setObjectName("lien")
        self.btn_maj_notes.setCursor(Qt.PointingHandCursor)
        self.btn_maj_notes.clicked.connect(self._ouvrir_page_maj)
        ligne_maj.addWidget(self.btn_maj_notes)
        self.btn_maj = BoutonTactique("Update now", "primaire")
        self.btn_maj.clicked.connect(self._mettre_a_jour_maintenant)
        ligne_maj.addWidget(self.btn_maj)
        self.btn_maj_fermer = QPushButton("✕")
        self.btn_maj_fermer.setObjectName("lien")
        self.btn_maj_fermer.setCursor(Qt.PointingHandCursor)
        self.btn_maj_fermer.setToolTip("Hide")
        self.btn_maj_fermer.clicked.connect(lambda: self.bandeau_maj.hide())
        ligne_maj.addWidget(self.btn_maj_fermer)
        self.bandeau_maj.setVisible(False)
        boite.addWidget(self.bandeau_maj)

        corps = QHBoxLayout()
        corps.setSpacing(16)
        corps.addWidget(self._construire_colonne_agents(), 1)
        corps.addWidget(self._construire_colonne_reglages(), 1)
        boite.addLayout(corps, 1)

        # ---- footer
        pied = QHBoxLayout()
        lien_conf = QPushButton("Privacy")
        lien_conf.setObjectName("lien")
        lien_conf.setCursor(Qt.PointingHandCursor)
        lien_conf.clicked.connect(lambda: DialogueConfidentialite(self).exec())
        pied.addWidget(lien_conf)
        lien_avance = QPushButton("Advanced tools")
        lien_avance.setObjectName("lien")
        lien_avance.setCursor(Qt.PointingHandCursor)
        lien_avance.clicked.connect(self._ouvrir_avance)
        pied.addWidget(lien_avance)
        version = QLabel(f"v{__version__}  ·  Unofficial project")
        version.setToolTip(portraits.MENTION_RIOT)
        version.setFont(theme.police(8.4, 500))
        version.setObjectName("faible")
        pied.addWidget(version)
        pied.addStretch(1)
        tester = BoutonTactique("Test alert", "secondaire")
        tester.setToolTip("Shows a preview of the notification, the card and the chime.")
        tester.clicked.connect(lambda: self._alerter(apercu=True))
        pied.addWidget(tester)
        quitter = BoutonTactique("Quit completely", "danger")
        quitter.setToolTip("Stops detection and closes the app (including the icon next to the clock).")
        quitter.clicked.connect(self.quitter)
        pied.addWidget(quitter)
        boite.addLayout(pied)

    def _construire_colonne_agents(self) -> QWidget:
        cadre, b = carte("Your favorite agent", "01")
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("Search agents…")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self._filtrer)
        b.addWidget(self.recherche)

        puces = QHBoxLayout()
        puces.setSpacing(0)
        self.groupe_roles = QButtonGroup(self)
        self.groupe_roles.setExclusive(True)
        for i, (code, libelle) in enumerate([("", "All")] + [(r, ROLES_PLURIEL[r]) for r in ROLES]):
            bouton = QPushButton(libelle)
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
        self.liste.setGridSize(QSize(96, 108))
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
            item.setToolTip(f"{a.nom} — {a.role}\nDouble-click to see the profile")
            item.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
            item.setSizeHint(DelegueAgent.TAILLE)
            self.liste.addItem(item)
        self.liste.currentItemChanged.connect(self._sur_agent_choisi)
        self.liste.itemDoubleClicked.connect(self._sur_double_clic)
        b.addWidget(self.liste, 1)

        # Strip: check for agents released after this version (progress and result)
        self.bandeau_portraits = QWidget()
        ligne_bp = QHBoxLayout(self.bandeau_portraits)
        ligne_bp.setContentsMargins(0, 0, 0, 0)
        ligne_bp.setSpacing(10)
        self.lbl_portraits = QLabel("Check for agents released after this version.")
        self.lbl_portraits.setObjectName("aide")
        self.lbl_portraits.setWordWrap(True)
        ligne_bp.addWidget(self.lbl_portraits, 1)
        self.btn_portraits = BoutonTactique("Check now", "primaire")
        self.btn_portraits.clicked.connect(self.telecharger_portraits)
        ligne_bp.addWidget(self.btn_portraits)
        self.bandeau_portraits.setVisible(False)
        b.addWidget(self.bandeau_portraits)

        self.apercu = ApercuAgent()
        self.apercu.profil_demande.connect(lambda: self.ouvrir_profil(self.agent_courant()))
        b.addWidget(self.apercu)
        return cadre

    def _construire_colonne_reglages(self) -> QWidget:
        conteneur = QWidget()
        colonne = QVBoxLayout(conteneur)
        colonne.setContentsMargins(0, 0, 12, 0)
        colonne.setSpacing(14)

        # ---- status
        c, b = carte("Detection status", "02")
        ligne_etat = QHBoxLayout()
        ligne_etat.setSpacing(10)
        self.led = Led(12)
        ligne_etat.addWidget(self.led, 0, Qt.AlignVCenter)
        self.lbl_etat = QLabel()
        self.lbl_etat.setFont(theme.police(22, 800, titre=True, espacement=-0.3))
        ligne_etat.addWidget(self.lbl_etat, 1)
        b.addLayout(ligne_etat)
        self.lbl_detail = QLabel()
        self.lbl_detail.setObjectName("aide")
        self.lbl_detail.setWordWrap(True)
        b.addWidget(self.lbl_detail)
        self.etapes = EtapesEtat()
        b.addWidget(self.etapes)
        self.btn_reprendre = BoutonTactique("Resume now", "primaire")
        self.btn_reprendre.clicked.connect(self.service.reprendre)
        self.btn_reprendre.hide()
        b.addWidget(self.btn_reprendre, 0, Qt.AlignLeft)
        colonne.addWidget(c)

        # ---- detection
        c, b = carte("Detection", "03")
        self.int_detection = Interrupteur()
        self.int_detection.toggled.connect(self._basculer_detection)
        b.addWidget(LigneReglage(
            "Screen detection",
            "Local analysis of the VALORANT window, about once a second.",
            self.int_detection,
        ))
        b.addWidget(separateur())
        self.int_premier_plan = Interrupteur(petit=True)
        self.int_premier_plan.toggled.connect(self._changer_premier_plan)
        b.addWidget(LigneReglage(
            "Only when VALORANT is in the foreground",
            "Nothing is captured while you're in another window. Turn it off if the game is on a second screen.",
            self.int_premier_plan,
        ))
        self.combo_veille = QComboBox()
        for minutes in VEILLES:
            self.combo_veille.addItem("Off" if minutes == 0 else f"{minutes} min", minutes)
        self.combo_veille.currentIndexChanged.connect(self._changer_veille)
        b.addWidget(LigneReglage(
            "Sleep after agent select",
            "Pauses during the match to leave the CPU to the game.",
            self.combo_veille,
        ))
        colonne.addWidget(c)

        # ---- alerts
        c, b = carte("Alerts", "04")
        self.int_notifications = Interrupteur()
        self.int_notifications.toggled.connect(self._changer_notifications)
        b.addWidget(LigneReglage(
            "Show notifications",
            "When agent select is confirmed (once per agent select).",
            self.int_notifications,
        ))
        b.addWidget(separateur())
        self.int_windows = Interrupteur(petit=True)
        self.int_windows.toggled.connect(lambda v: self._changer("notif_windows", v))
        self.ligne_windows = LigneReglage("Windows notification", "", self.int_windows, retrait=6)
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
            "Agent card", "Small, never takes focus, lets clicks through.", groupe_fiche, retrait=6
        )
        b.addWidget(self.ligne_fiche)

        self.int_son = Interrupteur(petit=True)
        self.int_son.toggled.connect(lambda v: self._changer("son", v))
        self.ligne_son = LigneReglage("Subtle chime", "", self.int_son, retrait=6)
        b.addWidget(self.ligne_son)
        colonne.addWidget(c)

        # ---- window
        c, b = carte("Window behavior", "05")
        self.radio_normale = QRadioButton("Open normally")
        self.radio_reduite = QRadioButton("Minimized to the taskbar")
        groupe = QButtonGroup(self)
        groupe.addButton(self.radio_normale)
        groupe.addButton(self.radio_reduite)
        for radio, aide in (
            (self.radio_normale, "Shows at launch. The ✕ button closes the app."),
            (self.radio_reduite, "Starts minimized. The ✕ button minimizes it and detection keeps running."),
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
        afficher = QAction("Show window", self)
        afficher.triggered.connect(self.afficher_premier_plan)
        menu.addAction(afficher)
        menu.addSeparator()
        self.action_detection = QAction("Screen detection", self, checkable=True)
        self.action_detection.triggered.connect(self._detection_depuis_menu)
        menu.addAction(self.action_detection)
        self.action_notifications = QAction("Notifications", self, checkable=True)
        self.action_notifications.triggered.connect(self.int_notifications.setChecked)
        menu.addAction(self.action_notifications)
        menu.addSeparator()
        quitter = QAction("Quit completely", self)
        quitter.triggered.connect(self.quitter)
        menu.addAction(quitter)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._sur_clic_tray)
        self.tray.show()

    # ================================================================ settings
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
            self.lbl_detail.setText(f"Couldn't save settings: {exc}")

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

    # ================================================================ startup / shutdown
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
        try:
            mise_a_jour.nettoyer()
        except OSError:
            pass
        QTimer.singleShot(8000, self._verifier_maj_si_besoin)
        self._minuteur_maj.start()

    def _portraits_au_demarrage(self) -> None:
        installes = portraits.portraits_installes()
        if portraits.doit_telecharger(self.reglages.portraits_auto, installes, self.reglages.portraits_maj):
            # Silent: every agent known when this version was built is bundled.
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
        self._minuteur_maj.stop()
        self._attente_jeu.stop()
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

    # ================================================================ handlers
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

    def _sur_double_clic(self, item: QListWidgetItem) -> None:
        self.ouvrir_profil(next((a for a in self.agents if a.cle == item.data(Qt.UserRole)), None))

    def ouvrir_profil(self, agent: Agent | None) -> None:
        if agent is not None:
            DialogueProfil(agent, self).exec()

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
        """Manual check for new agents (button). Asks first only when automatic mode is off."""
        if self._telechargement is not None and self._telechargement.isRunning():
            return
        if not self.reglages.portraits_auto and DialoguePortraits(self).exec() != QDialog.Accepted:
            return
        self._lancer_telechargement(silencieux=False)

    def changer_portraits_auto(self, actif: bool) -> None:
        self._changer("portraits_auto", actif)
        if actif and not self.reglages.portraits_maj:
            self._lancer_telechargement(silencieux=False)

    def _lancer_telechargement(self, silencieux: bool) -> None:
        if self._telechargement is not None and self._telechargement.isRunning():
            return
        self._telechargement_silencieux = silencieux
        if not silencieux:
            self.bandeau_portraits.show()
            self.btn_portraits.hide()
            self.lbl_portraits.setText("Checking for new agents…")
        self._telechargement = TelechargementPortraits({a.cle for a in self.agents}, self)
        if not silencieux:
            self._telechargement.progression.connect(
                lambda i, n, nom: self.lbl_portraits.setText(f"Checking for new agents — {i}/{n}")
            )
        self._telechargement.fini.connect(self._portraits_termines)
        self._telechargement.start()

    def _portraits_termines(self, resultat, erreur: str) -> None:
        silencieux = self._telechargement_silencieux
        if resultat is None or resultat.verifies == 0:
            if silencieux:
                return  # offline? the bundled agents are all there anyway
            self.btn_portraits.setText("Retry")
            self.btn_portraits.show()
            self.bandeau_portraits.show()
            self.lbl_portraits.setText("Couldn't reach valorant-api.com to check for new agents.")
            return
        self.reglages.portraits_maj = date.today().isoformat()
        self._planifier_sauvegarde()
        if resultat.telecharges:
            profils.vider_cache()
            banniere.vider_cache()
            pixmap_agent.cache_clear()
            self.liste.viewport().update()
            self.apercu.update()
        if resultat.nouveaux_agents:
            self.bandeau_portraits.show()
            self.btn_portraits.hide()
            self.lbl_portraits.setText(
                f"New agents available at next launch: {', '.join(resultat.nouveaux_agents)}."
            )
            if self.tray and self.reglages.notifications:
                self.tray.showMessage(NOM_APP, f"New agents: {', '.join(resultat.nouveaux_agents)}.", icone_app(), 3000)
        elif not silencieux:
            self.lbl_portraits.setText("You already have every agent.")
            QTimer.singleShot(3500, self.bandeau_portraits.hide)

    # ================================================================ updates
    def _verifier_maj_si_besoin(self) -> None:
        if mise_a_jour.doit_verifier(self.reglages.maj_verifier, self.reglages.maj_derniere):
            self.verifier_maj(manuel=False)
        elif self._installeur_pret is not None:
            self._installer_si_possible()

    def verifier_maj(self, manuel: bool = True) -> None:
        """Asks GitHub for the latest version (button in Advanced tools, or automatic)."""
        if self._verif_maj is not None and self._verif_maj.isRunning():
            return
        self._verif_maj_manuelle = manuel
        if manuel:
            self._bandeau_maj("Checking for updates…", bouton=None)
        self._verif_maj = VerificationMaj(self)
        self._verif_maj.fini.connect(self._maj_verifiee)
        self._verif_maj.start()

    def _maj_verifiee(self, version, erreur: str) -> None:
        manuel = self._verif_maj_manuelle
        if erreur:
            if manuel:
                self._bandeau_maj("Couldn't reach GitHub to check for updates. Try again later.", bouton=None)
            return
        self.reglages.maj_derniere = datetime.now().isoformat(timespec="seconds")
        self._planifier_sauvegarde()
        if version is None:
            if manuel:
                self._bandeau_maj(f"You're up to date: version {__version__}.", bouton=None)
                QTimer.singleShot(4000, self.bandeau_maj.hide)
            return
        self._maj_dispo = version
        if mise_a_jour.est_installee() and self.reglages.maj_auto:
            self._telecharger_maj(silencieux=not manuel)
            return
        if mise_a_jour.est_installee():
            self._bandeau_maj(f"Version {version.version} is available.", bouton="Update now")
        else:
            self._bandeau_maj(
                f"Version {version.version} is available. This portable copy can't update itself: "
                "download the new version from GitHub.", bouton="Download")
        self._signaler_maj(version, f"Version {version.version} is available.")

    def _telecharger_maj(self, silencieux: bool) -> None:
        if self._maj_dispo is None or (self._dl_maj is not None and self._dl_maj.isRunning()):
            return
        if not silencieux:
            self._bandeau_maj(f"Downloading version {self._maj_dispo.version}…", bouton=None)
        self._dl_maj = TelechargementMaj(self._maj_dispo, self)
        if not silencieux:
            self._dl_maj.progression.connect(self._progression_maj)
        self._dl_maj.fini.connect(lambda chemin, erreur: self._maj_telechargee(chemin, erreur, silencieux))
        self._dl_maj.start()

    def _progression_maj(self, recu: int, total: int) -> None:
        if total and self._maj_dispo is not None:
            self.lbl_maj.setText(f"Downloading version {self._maj_dispo.version}… {100 * recu // total}%")

    def _maj_telechargee(self, chemin, erreur: str, silencieux: bool) -> None:
        v = self._maj_dispo
        if chemin is None or v is None:
            if not silencieux or "SHA-256" in erreur:
                self._bandeau_maj(
                    "The update couldn't be downloaded or didn't pass the SHA-256 check, so nothing was installed. "
                    "It will be tried again later.", bouton=None)
            return
        self._installeur_pret = chemin
        self._installer_si_possible(force=not silencieux)

    def _jeu_occupe(self) -> bool:
        """VALORANT is running, or agent select is in progress: never update at that moment."""
        if self._statut[0] in ("match", "non_confirme", "selection"):
            return True
        try:
            return trouver_fenetre_valorant() is not None
        except Exception:  # noqa: BLE001 - when in doubt, wait
            return True

    def _installer_si_possible(self, force: bool = False) -> None:
        if self._installeur_pret is None or self._maj_dispo is None:
            self._attente_jeu.stop()
            return
        v = self._maj_dispo
        if not force and self._jeu_occupe():
            if not self._attente_jeu.isActive():
                self._attente_jeu.start()
                self._bandeau_maj(
                    f"Version {v.version} is ready. It will install by itself once VALORANT is closed.",
                    bouton="Install now")
            return
        self._attente_jeu.stop()
        try:
            mise_a_jour.lancer_installation(self._installeur_pret)
        except OSError as exc:
            self._bandeau_maj(f"Couldn't start the update: {exc}", bouton="Download")
            return
        self._bandeau_maj(f"Updating to version {v.version}. The app restarts in a few seconds…", bouton=None)
        if self.tray:
            self.tray.showMessage(NOM_APP, f"Updating to version {v.version}. The app restarts in a few seconds.",
                                  icone_app(), 4000)
        QTimer.singleShot(1500, self.quitter)

    def _mettre_a_jour_maintenant(self) -> None:
        v = self._maj_dispo
        if v is None:
            return
        if not mise_a_jour.est_installee():
            self._ouvrir_page_maj()
            return
        if self._installeur_pret is not None:
            self._installer_si_possible(force=True)
        else:
            self._telecharger_maj(silencieux=False)

    def _ouvrir_page_maj(self) -> None:
        QDesktopServices.openUrl(QUrl(self._maj_dispo.page if self._maj_dispo else mise_a_jour.URL_PAGE))

    def _bandeau_maj(self, texte: str, bouton: str | None) -> None:
        self.lbl_maj.setText(texte)
        self.btn_maj.setVisible(bouton is not None)
        if bouton:
            self.btn_maj.setText(bouton)
        self.btn_maj_notes.setVisible(self._maj_dispo is not None)
        self.bandeau_maj.show()

    def _signaler_maj(self, v, message: str) -> None:
        """Tray message, once per version and per session."""
        if self.tray and self.reglages.notifications and self._maj_signalee != v.version:
            self._maj_signalee = v.version
            self.tray.showMessage(NOM_APP, message, icone_app(), 4000)

    def changer_maj_verifier(self, actif: bool) -> None:
        self._changer("maj_verifier", actif)
        if actif:
            self._verifier_maj_si_besoin()

    def changer_maj_auto(self, actif: bool) -> None:
        self._changer("maj_auto", actif)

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

    # ================================================================ status and alerts
    def _sur_statut(self, code: str, detail: str) -> None:
        self._statut = (code, detail)
        titre, couleur, etape, incertain = STATUTS.get(code, STATUTS["attente"])
        if code == "selection":
            agent = self.agent_courant()
            if agent:
                detail = f"Your favorite agent: {agent.nom}. Pick them yourself in VALORANT."
        self.lbl_etat.setText(titre)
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
                self.lbl_detail.setText("Notifications are off: turn them on to see the preview.")
            return
        message = f"Agent select is open — your favorite agent is {agent.nom}"
        if r.notif_windows and self.tray:
            titre = "Alert preview" if apercu else NOM_APP
            self.tray.showMessage(titre, message, QIcon(pixmap_agent(agent, 64, 2.0)), 6000)
        if r.fiche_agent:
            self.fiche.afficher(agent, r.coin_fiche, titre="ALERT PREVIEW" if apercu else "AGENT SELECT OPEN")
        if r.son:
            jouer_alerte()
