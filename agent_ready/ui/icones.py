"""Icônes dessinées par l'application, style « Protocole » (aucun visuel officiel inclus).

Tu peux utiliser tes propres images : place `jett.png`, `kayo.png`… dans le
dossier « icones » des réglages (Outils avancés > Dossier des icônes).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from ..agents import COULEURS_ROLES, Agent
from ..config import dossier_config
from . import theme

EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")


def dossier_icones() -> Path:
    d = dossier_config() / "icones"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _image_perso(agent: Agent) -> Path | None:
    """Ton image (dossier « icones ») en priorité, sinon le portrait téléchargé (dossier « portraits »)."""
    for ext in EXTENSIONS:
        chemin = dossier_icones() / f"{agent.cle}{ext}"
        if chemin.exists():
            return chemin
    portrait = dossier_config() / "portraits" / f"{agent.cle}.png"
    return portrait if portrait.exists() else None


def hachures(p: QPainter, zone: QPainterPath, couleur: QColor, pas: float, epaisseur: float = 1.0) -> None:
    """Hachures diagonales à 45°, limitées à une forme."""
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
    """Losange coloré du rôle avec son pictogramme."""
    forme = QPolygonF([centre + QPointF(0, -r), centre + QPointF(r, 0), centre + QPointF(0, r), centre + QPointF(-r, 0)])
    p.setPen(QPen(QColor(theme.ENCRE), max(1.0, r * 0.22)))
    p.setBrush(QColor(COULEURS_ROLES.get(role, theme.ROUGE)))
    p.drawPolygon(forme)
    g = r * 0.42
    x, y = centre.x(), centre.y()
    encre = QColor(theme.ENCRE)
    p.setPen(QPen(encre, max(1.0, r * 0.17), Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
    p.setBrush(Qt.NoBrush)
    if role == "Duelliste":          # chevron d'assaut
        p.drawPolyline(QPolygonF([QPointF(x - g * 0.6, y - g * 0.8), QPointF(x + g * 0.5, y), QPointF(x - g * 0.6, y + g * 0.8)]))
    elif role == "Initiateur":       # repérage
        p.drawEllipse(centre, g * 0.75, g * 0.75)
        p.setBrush(encre)
        p.drawEllipse(centre, g * 0.2, g * 0.2)
    elif role == "Contrôleur":       # zone contrôlée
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
    forme = theme.chanfrein(rect, taille * 0.2, "hd bg")
    base = QColor(agent.couleur)

    perso = _image_perso(agent)
    image = QPixmap(str(perso)) if perso else QPixmap()

    # fond : dégradé à la couleur de l'agent + hachures
    degrade = QLinearGradient(rect.topLeft(), rect.bottomRight())
    degrade.setColorAt(0.0, theme.melange(base, "#FFFFFF", 0.08))
    degrade.setColorAt(0.55, theme.melange(base, theme.NUIT, 0.45))
    degrade.setColorAt(1.0, theme.melange(base, theme.ENCRE, 0.8))
    p.fillPath(forme, QBrush(degrade))
    hachures(p, forme, QColor(255, 255, 255, 18), max(3.0, taille * 0.085))

    if not image.isNull():
        # portrait (fond transparent) posé sur le dégradé, recadré dans la tuile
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
        p.setFont(theme.police(max(6.0, taille * 0.29), 800, titre=True))
        zone_txt = rect.adjusted(taille * 0.1, 0, 0, -taille * 0.06)
        p.setPen(QColor(0, 0, 0, 120))
        p.drawText(zone_txt.translated(0, max(1.0, taille * 0.02)), Qt.AlignLeft | Qt.AlignVCenter, agent.sigle)
        p.setPen(QColor(theme.CREME))
        p.drawText(zone_txt, Qt.AlignLeft | Qt.AlignVCenter, agent.sigle)

    # filet + liseré lumineux en haut
    p.setPen(QPen(QColor(255, 255, 255, 46), 1))
    p.setBrush(Qt.NoBrush)
    p.drawPath(forme)
    p.setPen(QPen(theme.melange(base, "#FFFFFF", 0.35), max(1.0, taille * 0.03)))
    p.drawLine(QPointF(rect.left() + 1, rect.top() + 1), QPointF(rect.left() + taille * 0.38, rect.top() + 1))

    r = taille * 0.17
    losange_role(p, agent.role, QPointF(taille - r - taille * 0.06, taille - r - taille * 0.06), r)
    p.end()
    return px


def pixmap_app(taille: int = 64) -> QPixmap:
    """Icône de l'application : tuile rouge chanfreinée, crochets de visée et coche « prêt »."""
    px = QPixmap(taille, taille)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    t = float(taille)
    rect = QRectF(0.5, 0.5, t - 1, t - 1)
    forme = theme.chanfrein(rect, t * 0.24, "hd bg")
    degrade = QLinearGradient(rect.topLeft(), rect.bottomRight())
    degrade.setColorAt(0.0, QColor("#FF5C69"))
    degrade.setColorAt(1.0, QColor("#B32F3B"))
    p.fillPath(forme, QBrush(degrade))
    if taille >= 32:
        hachures(p, forme, QColor(255, 255, 255, 22), t * 0.1, max(1.0, t * 0.02))
    creme = QColor(theme.CREME)
    e = max(1.6, t * 0.07)
    p.setPen(QPen(creme, e, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
    p.setBrush(Qt.NoBrush)
    m, l = t * 0.17, t * 0.2
    # crochets aux deux coins non coupés
    p.drawPolyline(QPolygonF([QPointF(m, m + l), QPointF(m, m), QPointF(m + l, m)]))
    p.drawPolyline(QPolygonF([QPointF(t - m, t - m - l), QPointF(t - m, t - m), QPointF(t - m - l, t - m)]))
    # coche « prêt »
    p.setPen(QPen(creme, max(2.0, t * 0.1), Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
    p.drawPolyline(QPolygonF([QPointF(t * 0.3, t * 0.52), QPointF(t * 0.44, t * 0.66), QPointF(t * 0.72, t * 0.36)]))
    p.end()
    return px


def icone_app() -> QIcon:
    icone = QIcon()
    for t in (16, 20, 24, 32, 48, 64, 128, 256):
        icone.addPixmap(pixmap_app(t))
    return icone
