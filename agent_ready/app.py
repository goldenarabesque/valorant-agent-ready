"""Démarrage de l'application."""

from __future__ import annotations

import sys

from . import NOM_APP, garde_reseau


def _reglages_windows() -> None:
    """Priorité processeur basse (le jeu passe toujours avant) + identité propre dans la barre des tâches."""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS)
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ValorantAgentReady.App")
    except (AttributeError, OSError):
        pass


def main() -> int:
    # Toute tentative de connexion réseau échouera à partir d'ici.
    garde_reseau.activer()
    _reglages_windows()

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtWidgets import QApplication

    from .agents import charger_agents
    from .config import Reglages
    from .detecteur import charger_regles
    from .ui import theme
    from .ui.fenetre import FenetrePrincipale

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(NOM_APP)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setFont(theme.police(10))
    app.setStyleSheet(theme.FEUILLE)

    # Une seule instance : un deuxième lancement réaffiche la fenêtre existante.
    # (QLocalServer = canal nommé local du système, pas une connexion réseau.)
    nom_canal = "valorant-agent-ready-instance"
    sonde = QLocalSocket()
    sonde.connectToServer(nom_canal)
    if sonde.waitForConnected(300):
        sonde.write(b"afficher")
        sonde.flush()
        sonde.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(nom_canal)
    serveur = QLocalServer()
    serveur.listen(nom_canal)

    reglages = Reglages.charger()
    fenetre = FenetrePrincipale(reglages, charger_agents(), charger_regles())

    def nouvelle_instance() -> None:
        connexion = serveur.nextPendingConnection()
        if connexion is not None:
            connexion.disconnectFromServer()
        fenetre.afficher_premier_plan()

    serveur.newConnection.connect(nouvelle_instance)
    fenetre.demarrer()
    code = app.exec()
    serveur.close()
    return code
