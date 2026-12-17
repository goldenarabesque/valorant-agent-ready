"""Empreintes structurelles (calibration facultative).

Une empreinte = 256 bits calculés sur des bandes stables de l'écran : chaque
bit dit seulement si une petite case contient beaucoup de contours (texte,
boutons, grille d'icônes) ou non. Elle ne permet pas de reconstituer l'image.
C'est la seule trace conservée après une calibration.
"""

from __future__ import annotations

import cv2
import numpy as np

# Zones utilisées pour chaque écran : (gauche, haut, droite, bas, colonnes, lignes)
# 16 colonnes x 8 lignes x 2 zones = 256 bits, ou 16 x 16 x 1 zone = 256 bits.
ZONES = {
    # Sélection : bandeau du haut (minuteur, équipes) + bas (grille d'agents, bouton).
    # Le centre (illustration de l'agent survolé) varie trop : il est ignoré.
    "selection": [(0.15, 0.00, 0.85, 0.18, 16, 8), (0.15, 0.62, 0.85, 1.00, 16, 8)],
    # Match trouvé : grand titre au centre.
    "match_trouve": [(0.12, 0.25, 0.88, 0.75, 16, 16)],
}
NB_BITS = 256


SEUIL_CONTOURS = 6.0  # en dessous, une case est considérée comme « vide » (fond flou)


def calculer(image_bgr: np.ndarray, type_: str) -> int:
    gris = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    h, w = gris.shape
    gx = cv2.Sobel(gris, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gris, cv2.CV_32F, 0, 1, ksize=3)
    contours = cv2.magnitude(gx, gy)
    bits: list[np.ndarray] = []
    for g, ha, d, b, colonnes, lignes in ZONES[type_]:
        y0, y1 = int(ha * h), max(int(ha * h) + 1, int(b * h))
        x0, x1 = int(g * w), max(int(g * w) + 1, int(d * w))
        cases = cv2.resize(contours[y0:y1, x0:x1], (colonnes, lignes), interpolation=cv2.INTER_AREA)
        seuil = max(float(np.median(cases)), SEUIL_CONTOURS)
        bits.append((cases > seuil).ravel())
    tous = np.concatenate(bits)
    return int("".join("1" if x else "0" for x in tous), 2)


def vers_hex(empreinte: int) -> str:
    return f"{empreinte:064x}"


def depuis_hex(texte: str) -> int:
    return int(texte, 16)


def similarite(a: int, b: int) -> float:
    """1.0 = identiques, ~0.5 = sans rapport."""
    return 1.0 - bin(a ^ b).count("1") / NB_BITS
