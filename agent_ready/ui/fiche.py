"""Discreet card shown when agent select opens.

- Never takes focus (the game stays in the foreground).
- Lets clicks pass through (it can't block a button in the game).
- Small, in the corner of your choice, hides on its own (time bar at the bottom).
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QBrush, QColor, QGuiApplication, QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget

from ..agents import Agent
from ..capture import trouver_fenetre_valorant
from . import banniere, theme
from .icones import pixmap_agent
from .widgets import lueur, verre

DUREE_AFFICHAGE_MS = 7000
MARGE = 24


def zone_ecran_du_jeu() -> QRect:
    """Available area of the screen VALORANT is on (otherwise the primary screen)."""
    fenetre = trouver_fenetre_valorant()
    if fenetre is not None and not fenetre.reduite:
        cx, cy = fenetre.centre  # pixels physiques
        for ecran in QGuiApplication.screens():
            g = ecran.geometry()
            ratio = ecran.devicePixelRatio()
            # Qt 6 keeps each screen's origin in physical pixels; only the size is scaled.
            physique = QRect(g.topLeft(), g.size() * ratio)
            if physique.contains(cx, cy):
                return ecran.availableGeometry()
    principal = QGuiApplication.primaryScreen()
    return principal.availableGeometry() if principal else QRect(0, 0, 1280, 720)


class FicheAgent(QWidget):
    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
            | Qt.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(440, 136)
        self._agent: Agent | None = None
        self._titre = "Agent select is open"
        self._progres = 1.0
        self._disparition = False

        self._fondu = QPropertyAnimation(self, b"windowOpacity", self)
        self._fondu.setDuration(200)
        self._fondu.setEasingCurve(QEasingCurve.OutCubic)
        self._fondu.finished.connect(self._fin_fondu)

        self._temps = QVariantAnimation(self)
        self._temps.setStartValue(1.0)
        self._temps.setEndValue(0.0)
        self._temps.setDuration(DUREE_AFFICHAGE_MS)
        self._temps.valueChanged.connect(self._sur_temps)

        self._minuteur = QTimer(self)
        self._minuteur.setSingleShot(True)
        self._minuteur.timeout.connect(self._disparaitre)

    def afficher(self, agent: Agent, coin: str, zone: QRect | None = None, titre: str = "Agent select is open") -> None:
        self._agent, self._titre = agent, titre
        zone = zone or zone_ecran_du_jeu()
        x = zone.right() - self.width() - MARGE if "droite" in coin else zone.left() + MARGE
        y = zone.top() + MARGE if "haut" in coin else zone.bottom() - self.height() - MARGE
        self.move(QPoint(x, y))
        self._fondu.stop()
        self._disparition = False
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self._fondu.setStartValue(0.0)
        self._fondu.setEndValue(0.97)
        self._fondu.start()
        self._temps.stop()
        self._progres = 1.0
        self._temps.start()
        self._minuteur.start(DUREE_AFFICHAGE_MS)
        self.update()

    def _sur_temps(self, valeur) -> None:
        self._progres = float(valeur)
        self.update()

    def _disparaitre(self) -> None:
        self._fondu.stop()
        self._disparition = True
        self._fondu.setStartValue(self.windowOpacity())
        self._fondu.setEndValue(0.0)
        self._fondu.start()

    def _fin_fondu(self) -> None:
        if self._disparition:
            self._disparition = False
            self._temps.stop()
            self.hide()

    def paintEvent(self, _evt) -> None:
        if not self._agent:
            return
        a = self._agent
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        forme = theme.arrondi(r, 22)
        base = QColor(a.couleur)
        ratio = max(self.devicePixelRatioF(), 2.0)
        # official banner with the portrait on the right, text on the left
        if banniere.peindre(p, forme, r, a, hauteur_corps=r.height() * 2.6, x_tete=r.right() - 84,
                            haut=r.top() + 8, ratio=ratio, fondu=(0.5, 0.7)):
            x = 26
            largeur = self.width() - x - 150
        else:
            p.fillPath(forme, theme.couleur(theme.ENCRE, 238))
            fond = QLinearGradient(r.topLeft(), r.topRight())
            fond.setColorAt(0.0, theme.couleur(base, 70))
            fond.setColorAt(0.6, theme.couleur(base, 10))
            fond.setColorAt(1.0, theme.couleur(base, 0))
            p.fillPath(forme, QBrush(fond))
            p.save()
            p.setClipPath(forme)
            lueur(p, QPointF(66, r.center().y()), 110, base, 130)
            p.restore()
            taille = 84
            p.drawPixmap(24, round((self.height() - taille) / 2) - 3, pixmap_agent(a, taille, ratio))
            x = 24 + taille + 18
            largeur = self.width() - x - 18
        verre(p, forme, r, 1.2)
        point = QPointF(x + 4, 26)
        lueur(p, point, 10, QColor(theme.VERT), 140)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.VERT))
        p.drawEllipse(point, 4, 4)
        p.setPen(QColor(theme.VERT))
        p.setFont(theme.police(9, 700, titre=True))
        p.drawText(QRectF(x + 16, 17, largeur, 18), Qt.AlignLeft | Qt.AlignVCenter, self._titre)
        p.setPen(QColor(theme.GRIS))
        p.setFont(theme.police(9))
        p.drawText(QRectF(x, 40, largeur, 18), Qt.AlignLeft | Qt.AlignVCenter, "Your favorite agent is")
        p.setPen(QColor("white"))
        p.setFont(theme.police(24, 800, titre=True, espacement=-0.4))
        p.drawText(QRectF(x, 56, largeur, 40), Qt.AlignLeft | Qt.AlignVCenter, a.nom)
        p.setPen(QColor(theme.GRIS))
        p.setFont(theme.police(8.6))
        p.drawText(QRectF(x, 96, largeur, 16), Qt.AlignLeft | Qt.AlignVCenter, "Pick them yourself in VALORANT")

        # remaining-time bar
        barre = QRectF(24, r.bottom() - 12, r.width() - 48, 3)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 26))
        p.drawRoundedRect(barre, 1.5, 1.5)
        rempli = QRectF(barre.left(), barre.top(), barre.width() * self._progres, barre.height())
        p.setBrush(QBrush(theme.degrade_accent(barre)))
        p.drawRoundedRect(rempli, 1.5, 1.5)
