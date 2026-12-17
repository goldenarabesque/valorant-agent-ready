"""Test de bout en bout : vraie capture d'écran + OCR + machine à états + signaux Qt.

Affiche en plein écran une suite d'écrans synthétiques (file d'attente -> match
trouvé -> sélection -> partie) et vérifie que le service :
  - passe par « Match trouvé » puis « Sélection détectée » ;
  - émet UNE seule alerte de sélection ;
  - n'écrit aucun fichier.
Lancement (Linux) : xvfb-run -s "-screen 0 1280x720x24" python -m tests.bout_en_bout
Lancement (Windows) : python -m tests.bout_en_bout   (l'écran principal est utilisé)
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtGui import QImage, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from agent_ready import garde_reseau  # noqa: E402
from agent_ready.agents import charger_agents  # noqa: E402
from agent_ready.detecteur import charger_regles  # noqa: E402
from agent_ready.service import ServiceDetection  # noqa: E402
from tests import ecrans_synthetiques as ecr  # noqa: E402

# Certaines versions d'OpenCV (non « headless ») imposent leurs propres greffons Qt : on les ignore.
os.environ.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)

SCENARIO = [  # (écran, durée en secondes)
    (ecr.lobby(), 4),
    (ecr.match_trouve(), 3),
    (ecr.selection(survol="Jett"), 6),
    (ecr.en_jeu(), 7),
]


def vers_pixmap(bgr) -> QPixmap:
    rgb = bgr[:, :, ::-1].copy()
    h, w = rgb.shape[:2]
    return QPixmap.fromImage(QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy())


def main() -> int:
    garde_reseau.activer()
    dossier = Path(os.environ["APPDATA"])
    avant = {f for f in dossier.rglob("*") if f.is_file()}

    app = QApplication(sys.argv)
    ecran = QLabel()
    ecran.setScaledContents(True)
    ecran.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
    ecran.setGeometry(app.primaryScreen().geometry())
    ecran.show()

    service = ServiceDetection(charger_regles(), [a.nom for a in charger_agents()])
    statuts: list[tuple[float, str, str]] = []
    alertes: list[float] = []
    t0 = time.monotonic()
    service.statut.connect(lambda c, d: statuts.append((time.monotonic() - t0, c, d)))
    service.selection_ouverte.connect(lambda: alertes.append(time.monotonic() - t0))
    service.configurer(actif=True, mode_capture="ecran", numero_ecran=1, veille_minutes=0)

    etapes = list(SCENARIO)

    def suivant() -> None:
        if not etapes:
            service.arreter()
            app.quit()
            return
        image, duree = etapes.pop(0)
        ecran.setPixmap(vers_pixmap(image))
        QTimer.singleShot(duree * 1000, suivant)

    # Laisse la fenêtre s'afficher avant de lancer la détection.
    QTimer.singleShot(800, lambda: (suivant(), service.start()))
    app.exec()

    for t, c, d in statuts:
        print(f"{t:5.1f}s  {c:13s} {d}")
    print("Alertes de sélection :", [f"{t:.1f}s" for t in alertes])
    codes = [c for _, c, _ in statuts]
    nouveaux = {f for f in dossier.rglob("*") if f.is_file()} - avant
    ok = True
    for attendu in ("match", "selection"):
        if attendu not in codes:
            print(f"ÉCHEC : statut « {attendu} » jamais atteint")
            ok = False
    if "match" in codes and "selection" in codes and codes.index("match") > codes.index("selection"):
        print("ÉCHEC : ordre des états incorrect")
        ok = False
    if len(alertes) != 1:
        print(f"ÉCHEC : {len(alertes)} alerte(s) au lieu d'une")
        ok = False
    if codes and codes[-1] not in ("attente",):
        print(f"ÉCHEC : état final {codes[-1]} au lieu de « attente »")
        ok = False
    if nouveaux:
        print("ÉCHEC : fichiers créés :", nouveaux)
        ok = False
    print("RÉSULTAT :", "OK" if ok else "ÉCHEC")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
