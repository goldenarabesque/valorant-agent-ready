"""Agent icons in the "Protocole 2027" style: the official icon on a gradient tile, or initials.

You can use your own images: put `jett.png`, `kayo.png`… in the "icones"
settings folder (Advanced tools > Icons folder).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from ..agents import COULEURS_ROLES, Agent
from ..config import dossier_config
from ..profils import chemin_image
from . import theme

EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")


def dossier_icones() -> Path:
    d = dossier_config() / "icones"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _image_perso(agent: Agent) -> Path | None:
    """Your own image ("icones" folder) first, then the official icon (bundled or downloaded for a
    newer agent), then a portrait downloaded by an older version ("portraits" folder)."""
    for ext in EXTENSIONS:
        chemin = dossier_icones() / f"{agent.cle}{ext}"
        if chemin.exists():
            return chemin
    officielle = chemin_image(agent.cle, "icon")
    if officielle:
        return officielle
    ancien = dossier_config() / "portraits" / f"{agent.cle}.png"
    return ancien if ancien.exists() else None


def hachures(p: QPainter, zone: QPainterPath, couleur: QColor, pas: float, epaisseur: float = 1.0) -> None:
    """45° diagonal hatching, clipped to a shape."""
    r = zone.boundingRect()
    p.save()
    p.setClipPath(zone, Qt.IntersectClip)
    p.setPen(QPen(couleur, epaisseur))
    x = r.left() - r.height()
    while x < r.right():
        p.drawLine(QPointF(x, r.bottom()), QPointF(x + r.height(), r.top()))
        x += pas
    p.restore()


def losange_role(p: QPainter, role: str, centre: QPointF, r: float) -> None:
    """Round role badge with its pictogram."""
    p.setPen(QPen(QColor(theme.ENCRE), max(1.0, r * 0.24)))
    p.setBrush(QColor(COULEURS_ROLES.get(role, theme.ROUGE)))
    p.drawEllipse(centre, r, r)
    g = r * 0.5
    x, y = centre.x(), centre.y()
    encre = QColor(theme.ENCRE)
    p.setPen(QPen(encre, max(1.0, r * 0.18), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    if role == "Duelist":          # chevron d'assaut
        p.drawPolyline(QPolygonF([QPointF(x - g * 0.6, y - g * 0.8), QPointF(x + g * 0.5, y), QPointF(x - g * 0.6, y + g * 0.8)]))
    elif role == "Initiator":       # recon
        p.drawEllipse(centre, g * 0.75, g * 0.75)
        p.setBrush(encre)
        p.drawEllipse(centre, g * 0.2, g * 0.2)
    elif role == "Controller":       # controlled zone
        p.drawRect(QRectF(x - g * 0.7, y - g * 0.7, g * 1.4, g * 1.4))
        p.setBrush(encre)
        p.drawRect(QRectF(x - g * 0.25, y - g * 0.25, g * 0.5, g * 0.5))
    else:                            # rempart
        p.drawPolygon(QPolygonF([
            QPointF(x, y - g * 0.9), QPointF(x + g * 0.75, y - g * 0.45), QPointF(x + g * 0.55, y + g * 0.45),
            QPointF(x, y + g * 0.9), QPointF(x - g * 0.55, y + g * 0.45), QPointF(x - g * 0.75, y - g * 0.45),
        ]))


@lru_cache(maxsize=256)
def pixmap_agent(agent: Agent, taille: int, ratio: float = 1.0) -> QPixmap:
    px = QPixmap(round(taille * ratio), round(taille * ratio))
    px.setDevicePixelRatio(ratio)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
    rect = QRectF(0.5, 0.5, taille - 1, taille - 1)
    forme = theme.arrondi(rect, taille * 0.3)
    base = QColor(agent.couleur)

    perso = _image_perso(agent)
    image = QPixmap(str(perso)) if perso else QPixmap()

    # background: vivid gradient in the agent's color + soft top light
    degrade = QLinearGradient(rect.topLeft(), rect.bottomRight())
    degrade.setColorAt(0.0, theme.melange(base, "#FFFFFF", 0.12))
    degrade.setColorAt(0.6, theme.melange(base, theme.NUIT, 0.35))
    degrade.setColorAt(1.0, theme.melange(base, theme.ENCRE, 0.75))
    p.fillPath(forme, QBrush(degrade))
    lumiere = QLinearGradient(rect.topLeft(), QPointF(rect.left(), rect.top() + taille * 0.55))
    lumiere.setColorAt(0.0, QColor(255, 255, 255, 46))
    lumiere.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillPath(forme, QBrush(lumiere))

    if not image.isNull():
        # portrait (transparent background) over the gradient, cropped to the tile
        image = image.scaled(round(taille * ratio), round(taille * ratio), Qt.KeepAspectRatioByExpanding,
                             Qt.SmoothTransformation)
        image.setDevicePixelRatio(ratio)
        p.setClipPath(forme)
        largeur_img = image.width() / ratio
        p.drawPixmap(QPointF((taille - largeur_img) / 2, 0), image)
        ombre = QLinearGradient(QPointF(0, taille * 0.55), QPointF(0, taille))
        ombre.setColorAt(0.0, QColor(0, 0, 0, 0))
        ombre.setColorAt(1.0, QColor(10, 16, 22, 150))
        p.fillRect(rect, QBrush(ombre))
        p.setClipping(False)
    else:
        # sigle
        p.setFont(theme.police(max(6.0, taille * 0.27), 800, titre=True, espacement=-0.3))
        zone_txt = rect.adjusted(0, -taille * 0.04, 0, -taille * 0.04)
        p.setPen(QColor(0, 0, 0, 90))
        p.drawText(zone_txt.translated(0, max(1.0, taille * 0.02)), Qt.AlignCenter, agent.sigle)
        p.setPen(QColor("white"))
        p.drawText(zone_txt, Qt.AlignCenter, agent.sigle)

    # hairline outline
    contour = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    contour.setColorAt(0.0, QColor(255, 255, 255, 90))
    contour.setColorAt(1.0, QColor(255, 255, 255, 18))
    p.setPen(QPen(QBrush(contour), 1))
    p.setBrush(Qt.NoBrush)
    p.drawPath(forme)

    r = taille * 0.15
    losange_role(p, agent.role, QPointF(taille - r - taille * 0.04, taille - r - taille * 0.04), r)
    p.end()
    return px


def pixmap_app(taille: int = 64) -> QPixmap:
    """App icon: rounded red-to-pink tile, a padlock snapping shut with a "ready" check mark,
    and speed lines. At 24 px and below the speed lines go and the padlock is centered."""
    px = QPixmap(taille, taille)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    t = float(taille)
    rect = QRectF(0.5, 0.5, t - 1, t - 1)
    forme = theme.arrondi(rect, t * 0.28)
    p.fillPath(forme, QBrush(theme.degrade_accent(rect, "#FF5A63", "#E0246F")))
    lumiere = QLinearGradient(rect.topLeft(), QPointF(0, t * 0.6))
    lumiere.setColorAt(0.0, QColor(255, 255, 255, 70))
    lumiere.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillPath(forme, QBrush(lumiere))

    blanc = QColor("white")
    petit = taille <= 24
    cx = t * (0.5 if petit else 0.58)
    u = t * (1.08 if petit else 1.0)
    # padlock body
    largeur, hauteur = 0.42 * u, 0.33 * u
    corps = QRectF(cx - largeur / 2, t * 0.58 - hauteur * 0.2, largeur, hauteur)
    # closed shackle
    rayon = 0.118 * u
    epaisseur = max(1.6, 0.075 * u)
    haut = corps.top() - 0.10 * u
    anse = QPainterPath()
    anse.moveTo(QPointF(cx - rayon, corps.top() + epaisseur * 0.2))
    anse.lineTo(QPointF(cx - rayon, haut))
    anse.arcTo(QRectF(cx - rayon, haut - rayon, 2 * rayon, 2 * rayon), 180, -180)
    anse.lineTo(QPointF(cx + rayon, corps.top() + epaisseur * 0.2))
    p.setPen(QPen(blanc, epaisseur, Qt.SolidLine, Qt.FlatCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(anse)
    p.setPen(Qt.NoPen)
    p.setBrush(blanc)
    p.drawRoundedRect(corps, largeur * 0.2, largeur * 0.2)
    # "ready" check mark in the body
    x, y, w, h = corps.left(), corps.top(), corps.width(), corps.height()
    p.setPen(QPen(QColor("#C3164F"), max(1.4, t * 0.06), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPolyline(QPolygonF([QPointF(x + 0.27 * w, y + 0.52 * h), QPointF(x + 0.44 * w, y + 0.70 * h),
                              QPointF(x + 0.74 * w, y + 0.34 * h)]))
    if not petit:
        # speed lines: it locks in an instant
        p.setPen(QPen(theme.couleur(blanc, 170), max(1.2, t * 0.05), Qt.SolidLine, Qt.RoundCap))
        for ligne, depart in ((0.50, 0.17), (0.60, 0.12), (0.70, 0.20)):
            p.drawLine(QPointF(depart * t, ligne * t), QPointF(0.31 * t, ligne * t))
    p.end()
    return px


def icone_app() -> QIcon:
    icone = QIcon()
    for t in (16, 20, 24, 32, 48, 64, 128, 256):
        icone.addPixmap(pixmap_app(t))
    return icone
