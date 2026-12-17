"""End-to-end test: real screen capture + OCR + state machine + Qt signals.

Shows a sequence of synthetic screens full screen (queue -> match found ->
agent select -> match) and checks that the service:
  - goes through "Match found", then "Agent select detected";
  - sends ONE agent select alert;
  - writes no file.
Run (Linux): xvfb-run -s "-screen 0 1280x720x24" python -m tests.bout_en_bout
Run (Windows): python -m tests.bout_en_bout   (uses the primary screen)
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

# Some OpenCV builds (non-headless) force their own Qt plugins: ignore them.
os.environ.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)

SCENARIO = [  # (screen, duration in seconds)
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

    # Let the window show before starting detection.
    QTimer.singleShot(800, lambda: (suivant(), service.start()))
    app.exec()

    for t, c, d in statuts:
        print(f"{t:5.1f}s  {c:13s} {d}")
    print("Agent select alerts:", [f"{t:.1f}s" for t in alertes])
    codes = [c for _, c, _ in statuts]
    nouveaux = {f for f in dossier.rglob("*") if f.is_file()} - avant
    ok = True
    for attendu in ("match", "selection"):
        if attendu not in codes:
            print(f"FAIL: status '{attendu}' never reached")
            ok = False
    if "match" in codes and "selection" in codes and codes.index("match") > codes.index("selection"):
        print("FAIL: wrong state order")
        ok = False
    if len(alertes) != 1:
        print(f"FAIL: {len(alertes)} alert(s) instead of one")
        ok = False
    if codes and codes[-1] not in ("attente",):
        print(f"FAIL: final state {codes[-1]} instead of 'attente'")
        ok = False
    if nouveaux:
        print("FAIL: files created:", nouveaux)
        ok = False
    print("RESULT:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
