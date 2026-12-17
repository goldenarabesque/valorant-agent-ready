"""Fiche discrète affichée quand la sélection s'ouvre.

- Ne prend jamais le focus (le jeu reste au premier plan).
- Laisse passer les clics (elle ne peut pas bloquer un bouton du jeu).
- Petite, dans un coin au choix, disparaît seule (barre de temps en bas).
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from ..agents import Agent
from ..capture import trouver_fenetre_valorant
from . import theme
from .icones import hachures, pixmap_agent
from .widgets import crochets

DUREE_AFFICHAGE_MS = 7000
MARGE = 24


def zone_ecran_du_jeu() -> QRect:
    """Zone disponible de l'écran où se trouve VALORANT (sinon l'écran principal)."""
    fenetre = trouver_fenetre_valorant()
    if fenetre is not None and not fenetre.reduite:
        cx, cy = fenetre.centre  # pixels physiques
        for ecran in QGuiApplication.screens():
            g = ecran.geometry()
            ratio = ecran.devicePixelRatio()
            # Qt 6 garde l'origine des écrans en pixels physiques ; seule la taille est mise à l'échelle.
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
        self.setFixedSize(420, 126)
        self._agent: Agent | None = None
        self._titre = "SÉLECTION OUVERTE"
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

    def afficher(self, agent: Agent, coin: str, zone: QRect | None = None, titre: str = "SÉLECTION OUVERTE") -> None:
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
        forme = theme.chanfrein(r, 20, "hd bg")
        p.setPen(QPen(QColor(theme.TRAIT_FORT), 1))
        p.setBrush(theme.couleur(theme.ENCRE, 242))
        p.drawPath(forme)

        # côté droit : bande hachurée à la couleur de l'agent
        droite = QPainterPath()
        droite.addRect(QRectF(r.width() * 0.8, 0, r.width() * 0.2, r.height()))
        hachures(p, forme.intersected(droite), theme.couleur(a.couleur, 70), 7, 1.4)
        p.save()
        p.setClipPath(forme)
        # coin rouge à gauche
        coin = QPainterPath()
        coin.addPolygon(QPolygonF([QPointF(0, 0), QPointF(8, 0), QPointF(8, r.height() - 26), QPointF(0, r.height() - 18)]))
        p.fillPath(coin, QColor(theme.ROUGE))
        p.restore()
        crochets(p, r.adjusted(5, 5, -5, -5), 10, theme.couleur(theme.CREME, 150), 1.6, "hg bd")

        taille = 76
        p.drawPixmap(24, round((self.height() - taille) / 2) - 3,
                     pixmap_agent(a, taille, max(self.devicePixelRatioF(), 2.0)))
        x = 24 + taille + 16
        largeur = round(self.width() * 0.8) - x - 6
        p.fillRect(QRectF(x, 19, 8, 8), QColor(theme.ROUGE))
        p.setPen(QColor(theme.ROUGE))
        p.setFont(theme.police(9, 800, titre=True, espacement=2.2))
        p.drawText(QRectF(x + 15, 14, largeur, 18), Qt.AlignLeft | Qt.AlignVCenter, self._titre)
        p.setPen(QColor(theme.GRIS))
        p.setFont(theme.police(8.5, 700, titre=True, espacement=1.4))
        p.drawText(QRectF(x, 36, largeur, 16), Qt.AlignLeft | Qt.AlignVCenter, "TON AGENT PRÉFÉRÉ EST")
        p.setPen(QColor(theme.CREME))
        p.setFont(theme.police(25, 800, titre=True, espacement=1.0))
        p.drawText(QRectF(x, 50, largeur, 38), Qt.AlignLeft | Qt.AlignVCenter, a.nom.upper())
        p.setPen(QColor(theme.GRIS))
        p.setFont(theme.police(8.5))
        p.drawText(QRectF(x, 88, largeur, 16), Qt.AlignLeft | Qt.AlignVCenter, "Sélectionne-le toi-même dans VALORANT")

        # barre de temps restante
        y = r.bottom() - 5
        p.fillRect(QRectF(26, y, r.width() - 52, 2), theme.couleur(theme.TRAIT_FORT, 160))
        p.fillRect(QRectF(26, y, (r.width() - 52) * self._progres, 2), QColor(theme.ROUGE))
