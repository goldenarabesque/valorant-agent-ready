"""Layout fingerprints (optional calibration).

A fingerprint is 256 bits computed on stable bands of the screen: each bit only
says whether a small cell holds many edges (text, buttons, icon grid) or not.
The image can't be rebuilt from it. It is the only trace kept after calibration.
"""

from __future__ import annotations

import cv2
import numpy as np

# Areas used for each screen: (left, top, right, bottom, columns, rows)
# 16 columns x 8 rows x 2 areas = 256 bits, or 16 x 16 x 1 area = 256 bits.
ZONES = {
    # Agent select: top band (timer, teams) + bottom (agent grid, button).
    # The center (art of the hovered agent) varies too much: it is ignored.
    "selection": [(0.15, 0.00, 0.85, 0.18, 16, 8), (0.15, 0.62, 0.85, 1.00, 16, 8)],
    # Match found: large title in the center.
    "match_trouve": [(0.12, 0.25, 0.88, 0.75, 16, 16)],
}
NB_BITS = 256


SEUIL_CONTOURS = 6.0  # below this, a cell counts as "empty" (blurred background)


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
    """1.0 = identical, ~0.5 = unrelated."""
    return 1.0 - bin(a ^ b).count("1") / NB_BITS
