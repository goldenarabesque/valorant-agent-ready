"""Agent banners, in the spirit of the game's agent pages.

Layers, back to front: the agent's official gradient, the stylized name artwork, the
full portrait (framed on the head), then a dark veil on the left so text stays readable.
The silhouette and head position are measured once per agent on the portrait's alpha
channel, so bundled and downloaded portraits are framed the same way.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPixmap, QRadialGradient

from ..agents import Agent
from ..profils import chemin_image, profil
from . import theme

SEUIL_ALPHA = 24


@lru_cache(maxsize=96)
def _image(cle: str, type_: str) -> QImage | None:
    chemin = chemin_image(cle, type_)
    if chemin is None:
        return None
    image = QImage(str(chemin))
    return None if image.isNull() else image.convertToFormat(QImage.Format_ARGB32_Premultiplied)


@dataclass(frozen=True)
class Cadrage:
    boite: QRectF       # silhouette bounding box, image pixels
    tete: QPointF       # top of the head, image pixels
    corps: float        # height from the top of the head to the feet, image pixels


@lru_cache(maxsize=96)
def cadrage(cle: str) -> Cadrage | None:
    """Finds the silhouette and the head of the full portrait.

    The head is searched along the body's axis (center of mass from torso to knees): the first
    row where the silhouette fills most of a head-wide window, then up while it stays wide
    enough. Thin things held above the head (a raised rifle) or effects off to the side don't
    count, so the framing doesn't drift towards them.
    """
    image = _image(cle, "portrait")
    if image is None:
        return None
    petit = image.scaledToHeight(min(240, image.height()), Qt.FastTransformation).convertToFormat(QImage.Format_Alpha8)
    w, h, ligne = petit.width(), petit.height(), petit.bytesPerLine()
    alpha = np.frombuffer(petit.constBits(), np.uint8, count=ligne * h).reshape(h, ligne)[:, :w]
    masque = alpha > SEUIL_ALPHA
    lignes, colonnes = np.flatnonzero(masque.any(axis=1)), np.flatnonzero(masque.any(axis=0))
    if len(lignes) < 4:
        return None
    y0, y1, x0, x1 = int(lignes[0]), int(lignes[-1]) + 1, int(colonnes[0]), int(colonnes[-1]) + 1
    hb = y1 - y0
    bande = masque[y0 + int(hb * 0.35): y0 + int(hb * 0.75)]
    axe = float((bande * np.arange(w)).sum() / bande.sum()) if bande.any() else (x0 + x1) / 2
    k = max(3, int(hb * 0.08))
    g, d = max(0, int(axe - k)), min(w, int(axe + k) + 1)
    rempli = masque[:, g:d].mean(axis=1)
    pleins = np.flatnonzero(rempli[y0:y1] >= 0.6)
    ty = y0 + (int(pleins[0]) if len(pleins) else 0)
    limite = max(y0, ty - int(hb * 0.12))
    while ty > limite and rempli[ty - 1] >= 0.34:
        ty -= 1
    zone = alpha[ty:ty + max(2, int(hb * 0.07)), g:d].astype(np.float64).sum(axis=0)
    tx = g + float((zone * np.arange(len(zone))).sum() / zone.sum()) if zone.sum() else axe
    f = image.height() / h
    return Cadrage(QRectF(x0 * f, y0 * f, (x1 - x0) * f, hb * f), QPointF(tx * f, ty * f), max(1.0, (y1 - ty) * f))


@lru_cache(maxsize=48)
def _portrait(cle: str, hauteur_px: int) -> QPixmap | None:
    """Silhouette (bounding box) scaled to hauteur_px tall, in device pixels."""
    image, mesure = _image(cle, "portrait"), cadrage(cle)
    if image is None or mesure is None:
        return None
    return QPixmap.fromImage(image.copy(mesure.boite.toRect()).scaledToHeight(hauteur_px, Qt.SmoothTransformation))


@lru_cache(maxsize=48)
def _typo(cle: str, hauteur_px: int) -> QPixmap | None:
    image = _image(cle, "background")
    return QPixmap.fromImage(image.scaledToHeight(hauteur_px, Qt.SmoothTransformation)) if image else None


def a_un_portrait(agent: Agent) -> bool:
    return cadrage(agent.cle) is not None


def couleurs_officielles(agent: Agent) -> tuple[str, ...]:
    p = profil(agent.nom)
    return p.couleurs if p else (agent.couleur, theme.NUIT, agent.couleur, theme.NUIT)


@lru_cache(maxsize=32)
def _calque(cle: str, largeur: int, hauteur: int, hauteur_corps: int, x_tete: int, haut: int,
            ratio: float, fondu: tuple[float, float], opacite_typo: float) -> QPixmap | None:
    """Name artwork + portrait for a banner of the given size, faded out towards the left
    so the art never runs under the text. Cached: the alert card repaints often."""
    mesure = cadrage(cle)
    if mesure is None:
        return None
    echelle = hauteur_corps / mesure.corps
    portrait = _portrait(cle, round(mesure.boite.height() * echelle * ratio))
    if portrait is None:
        return None
    calque = QPixmap(round(largeur * ratio), round(hauteur * ratio))
    calque.setDevicePixelRatio(ratio)
    calque.fill(Qt.transparent)
    q = QPainter(calque)
    q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    typo = _typo(cle, round(hauteur * 1.3 * ratio))
    if typo is not None:
        typo.setDevicePixelRatio(ratio)
        q.setOpacity(opacite_typo)
        q.drawPixmap(QPointF(x_tete - typo.width() / ratio / 2, -hauteur * 0.15), typo)
        q.setOpacity(1.0)
    portrait.setDevicePixelRatio(ratio)
    q.drawPixmap(QPointF(x_tete - (mesure.tete.x() - mesure.boite.left()) * echelle,
                         haut - (mesure.tete.y() - mesure.boite.top()) * echelle), portrait)
    masque = QLinearGradient(QPointF(largeur * fondu[0], 0), QPointF(largeur * fondu[1], 0))
    masque.setColorAt(0.0, QColor(0, 0, 0, 0))
    masque.setColorAt(1.0, QColor(0, 0, 0, 255))
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    q.fillRect(QRectF(0, 0, largeur, hauteur), masque)
    q.end()
    return calque


def peindre(p: QPainter, forme: QPainterPath, r: QRectF, agent: Agent, *, hauteur_corps: float,
            x_tete: float, haut: float, ratio: float, fondu: tuple[float, float] = (0.4, 0.62),
            opacite_typo: float = 0.14) -> bool:
    """Paints the banner inside `forme`.

    hauteur_corps: on-screen height from the top of the head to the feet (only part of it fits in r);
    x_tete / haut: where the top of the head goes (widget coordinates);
    fondu: share of the width over which the art fades in, from the left.
    Returns False when the agent has no portrait, so the caller can draw its own fallback.
    """
    calque = _calque(agent.cle, round(r.width()), round(r.height()), round(hauteur_corps),
                     round(x_tete - r.left()), round(haut - r.top()), round(ratio, 2),
                     (round(fondu[0], 3), round(fondu[1], 3)), round(opacite_typo, 3))
    if calque is None:
        return False
    couleurs = couleurs_officielles(agent)
    principale = QColor(couleurs[0])

    p.save()
    p.setClipPath(forme)
    p.fillPath(forme, QColor(theme.ENCRE))
    degrade = QLinearGradient(r.topRight(), r.bottomLeft())
    degrade.setColorAt(0.0, principale)
    degrade.setColorAt(0.55, theme.melange(principale, couleurs[1], 0.65))
    degrade.setColorAt(1.0, QColor(couleurs[1]))
    p.fillRect(r, degrade)
    halo = QRadialGradient(QPointF(x_tete, r.top() + r.height() * 0.35), r.height() * 1.1)
    halo.setColorAt(0.0, theme.couleur(theme.melange(principale, "#FFFFFF", 0.35), 120))
    halo.setColorAt(1.0, theme.couleur(principale, 0))
    p.fillRect(r, halo)
    p.drawPixmap(r.topLeft(), calque)

    gauche = QLinearGradient(r.topLeft(), r.topRight())
    gauche.setColorAt(0.0, theme.couleur(theme.ENCRE, 235))
    gauche.setColorAt(fondu[0], theme.couleur(theme.ENCRE, 150))
    gauche.setColorAt(fondu[1], theme.couleur(theme.ENCRE, 0))
    p.fillRect(r, gauche)
    bas = QLinearGradient(QPointF(0, r.bottom() - r.height() * 0.4), QPointF(0, r.bottom()))
    bas.setColorAt(0.0, theme.couleur(theme.ENCRE, 0))
    bas.setColorAt(1.0, theme.couleur(theme.ENCRE, 140))
    p.fillRect(r, bas)
    p.restore()
    return True


def vider_cache() -> None:
    for f in (_image, cadrage, _portrait, _typo, _calque):
        f.cache_clear()
