"""Offscreen render of the interface (visual check during development)."""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtCore import QRect, QTimer
from PySide6.QtWidgets import QApplication
from agent_ready import garde_reseau
from agent_ready.agents import charger_agents
from agent_ready.config import Reglages
from agent_ready.detecteur import charger_regles
from agent_ready.ui import theme
from agent_ready.ui.fenetre import FenetrePrincipale
from agent_ready.ui.dialogues import DialogueAvance, DialogueConfidentialite
from agent_ready.ui.profil import DialogueProfil

garde_reseau.activer()
sortie = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), "apercu_agent_ready")
os.makedirs(sortie, exist_ok=True)
app = QApplication(sys.argv)
app.setStyle("Fusion"); app.setFont(theme.police(10)); app.setStyleSheet(theme.FEUILLE)
r = Reglages(); r.agent_prefere = "Jett"; r.detection_active = True; r.confidentialite_acceptee = True
f = FenetrePrincipale(r, charger_agents(), charger_regles())
f.resize(1060, 1020); f.liste.setFocus(); f.show()
etats = [("attente", "Queue detected."), ("match", "Agent select should open shortly."),
         ("non_confirme", "Not enough clues: no alert is sent."), ("selection", ""),
         ("veille", "Resumes automatically in 9:41"), ("desactivee", "Nothing is captured.")]
def capturer():
    for code, detail in etats:
        f._sur_statut(code, detail); app.processEvents()
        f.grab().save(f"{sortie}/fenetre_{code}.png")
    f.fiche.afficher(f.agent_courant(), "haut-droite", QRect(0, 0, 1280, 720)); app.processEvents()
    f.fiche.setWindowOpacity(1.0); f.fiche.grab().save(f"{sortie}/fiche.png")
    d = DialogueConfidentialite(f, activation=True); d.resize(600, 620); d.show(); app.processEvents(); d.grab().save(f"{sortie}/confidentialite.png"); d.close()
    a = DialogueAvance(f); a.resize(700, 1180); a.show(); app.processEvents(); a.grab().save(f"{sortie}/avance.png"); a.close()
    for nom in ("Jett", "Omen", "KAY/O"):
        d = DialogueProfil(next(x for x in f.agents if x.nom == nom), f); d.resize(760, 740); d.show(); app.processEvents()
        d.grab().save(f"{sortie}/profil_{nom.replace('/', '')}.png"); d.close()
    f.quitter()
QTimer.singleShot(300, capturer)
app.exec()
print("ok", sortie)
