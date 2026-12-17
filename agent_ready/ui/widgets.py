""""Protocole 2027" UI components: glass panels, glowing controls, soft motion."""

from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from ..agents import COULEURS_ROLES, Agent
from . import banniere, theme
from .icones import losange_role, pixmap_agent


# ------------------------------------------------------------------ helpers
def lueur(p: QPainter, centre: QPointF, rayon: float, couleur: QColor, intensite: int = 120) -> None:
    """Soft radial glow."""
    g = QRadialGradient(centre, rayon)
    g.setColorAt(0.0, theme.couleur(couleur, intensite))
    g.setColorAt(0.45, theme.couleur(couleur, intensite // 3))
    g.setColorAt(1.0, theme.couleur(couleur, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawEllipse(centre, rayon, rayon)


def verre(p: QPainter, forme: QPainterPath, r: QRectF, opacite: float = 1.0, teinte: QColor | None = None) -> None:
    """Frosted-glass fill: translucent gradient, hairline border, lit top edge."""
    fond = QLinearGradient(r.topLeft(), r.bottomLeft())
    base = teinte or QColor(255, 255, 255)
    fond.setColorAt(0.0, theme.couleur(base, min(255, round(20 * opacite))))
    fond.setColorAt(1.0, theme.couleur(base, min(255, round(7 * opacite))))
    p.fillPath(forme, QBrush(fond))
    bord = QLinearGradient(r.topLeft(), r.bottomLeft())
    bord.setColorAt(0.0, QColor(255, 255, 255, min(255, round(46 * opacite))))
    bord.setColorAt(0.35, QColor(255, 255, 255, min(255, round(16 * opacite))))
    bord.setColorAt(1.0, QColor(255, 255, 255, min(255, round(10 * opacite))))
    p.setPen(QPen(QBrush(bord), 1))
    p.setBrush(Qt.NoBrush)
    p.drawPath(forme)


def crochets(p: QPainter, r: QRectF, longueur: float, couleur: QColor, epaisseur: float = 2.0,
             coins: str = "hg hd bd bg") -> None:
    """Corner brackets (used as a subtle accent on the alert card)."""
    p.setPen(QPen(couleur, epaisseur, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    l, t, rr, b = r.left(), r.top(), r.right(), r.bottom()
    if "hg" in coins:
        p.drawPolyline(QPolygonF([QPointF(l, t + longueur), QPointF(l, t), QPointF(l + longueur, t)]))
    if "hd" in coins:
        p.drawPolyline(QPolygonF([QPointF(rr - longueur, t), QPointF(rr, t), QPointF(rr, t + longueur)]))
    if "bd" in coins:
        p.drawPolyline(QPolygonF([QPointF(rr, b - longueur), QPointF(rr, b), QPointF(rr - longueur, b)]))
    if "bg" in coins:
        p.drawPolyline(QPolygonF([QPointF(l + longueur, b), QPointF(l, b), QPointF(l, b - longueur)]))


def nom_filigrane(p: QPainter, texte: str, droite: float, bas: float, taille: float, couleur: QColor) -> None:
    """Large watermark name, filled with a fading gradient, right-aligned."""
    f = theme.police(taille, 900, titre=True, espacement=-1.0)
    largeur = QFontMetrics(f).horizontalAdvance(texte)
    chemin = QPainterPath()
    chemin.addText(QPointF(droite - largeur, bas), f, texte)
    g = QLinearGradient(QPointF(0, bas - taille * 1.3), QPointF(0, bas))
    g.setColorAt(0.0, couleur)
    g.setColorAt(1.0, theme.couleur(couleur, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawPath(chemin)


# ------------------------------------------------------------- switch
class Interrupteur(QAbstractButton):
    """Pill switch with a gradient track and a glowing knob."""

    def __init__(self, parent: QWidget | None = None, petit: bool = False) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self._l, self._h = (40, 22) if petit else (48, 26)
        self.setFixedSize(self._l + 6, self._h + 6)
        self._pos = 0.0
        self._anim = QPropertyAnimation(self, b"position", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._animer)

    def definir(self, coche: bool) -> None:
        """Sets the state without emitting a signal or animating."""
        self.blockSignals(True)
        self.setChecked(coche)
        self.blockSignals(False)
        self._anim.stop()
        self._pos = 1.0 if coche else 0.0
        self.update()

    def _lire_position(self) -> float:
        return self._pos

    def _ecrire_position(self, valeur: float) -> None:
        self._pos = valeur
        self.update()

    position = Property(float, _lire_position, _ecrire_position)

    def _animer(self, coche: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if coche else 0.0)
        self._anim.start()

    def sizeHint(self) -> QSize:
        return QSize(self._l + 6, self._h + 6)

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self._pos
        actif = self.isEnabled()
        piste = QRectF(3, 3, self._l, self._h)
        rayon = self._h / 2
        if t > 0.02 and actif:
            lueur(p, QPointF(piste.right() - rayon, piste.center().y()), self._h * 0.9, QColor(theme.ROUGE), round(70 * t))
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(255, 255, 255, 22 if actif else 10))
        p.drawRoundedRect(piste, rayon, rayon)
        if t > 0:
            p.setOpacity(t if actif else t * 0.4)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(theme.degrade_accent(piste)))
            p.drawRoundedRect(piste, rayon, rayon)
            p.setOpacity(1.0)
        d = self._h - 6
        x = piste.left() + 3 + t * (self._l - d - 6)
        bouton = QRectF(x, piste.top() + 3, d, d)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawEllipse(bouton.translated(0, 1))
        p.setBrush(QColor(255, 255, 255, 255 if actif else 130))
        p.drawEllipse(bouton)


# ------------------------------------------------------------------ buttons
class BoutonTactique(QPushButton):
    """Rounded button. variante: primaire (gradient) | secondaire (glass) | danger."""

    def __init__(self, texte: str, variante: str = "secondaire", parent: QWidget | None = None) -> None:
        super().__init__(texte, parent)
        self.variante = variante
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(theme.police(9.6, 650, titre=True, espacement=0.2))
        self.setMinimumHeight(40)
        self.setAttribute(Qt.WA_Hover)

    def sizeHint(self) -> QSize:
        largeur = QFontMetrics(self.font()).horizontalAdvance(self.text())
        return QSize(largeur + 44, 40)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        survol = self.underMouse() and self.isEnabled()
        appui = self.isDown()
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        forme = theme.arrondi(r, theme.RAYON_PETIT)
        texte = QColor(theme.CREME)
        if not self.isEnabled():
            verre(p, forme, r, 0.6)
            texte = QColor(theme.GRIS_FAIBLE)
        elif self.variante == "primaire":
            g = theme.degrade_accent(r, "#FF5E6B", "#FF4A92") if survol else theme.degrade_accent(r)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.setOpacity(0.85 if appui else 1.0)
            p.drawPath(forme)
            p.setOpacity(1.0)
            haut = QLinearGradient(r.topLeft(), r.bottomLeft())
            haut.setColorAt(0.0, QColor(255, 255, 255, 60))
            haut.setColorAt(0.5, QColor(255, 255, 255, 0))
            p.fillPath(forme, QBrush(haut))
            texte = QColor("white")
        elif self.variante == "danger":
            p.setPen(QPen(theme.couleur(theme.ROUGE, 200 if survol else 120), 1))
            p.setBrush(theme.couleur(theme.ROUGE, 46 if survol else 22))
            p.drawPath(forme)
            texte = QColor("white") if survol else QColor("#FF8C97")
        else:
            verre(p, forme, r, 1.6 if survol else 1.0)
        p.setPen(texte)
        p.setFont(self.font())
        p.drawText(self.rect(), Qt.AlignCenter, self.text())


# ------------------------------------------------------------------ panels
class LigneHUD(QWidget):
    """Expanding spacer in panel headers."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(4)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)


class PuceIndex(QWidget):
    """Small numbered chip in front of a panel title."""

    def __init__(self, texte: str) -> None:
        super().__init__()
        self._texte = texte
        self._f = theme.police(8, 700, chiffres=True)
        self.setFixedSize(QFontMetrics(self._f).horizontalAdvance(texte) + 16, 20)

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(theme.couleur(theme.ROUGE, 110), 1))
        p.setBrush(theme.couleur(theme.ROUGE, 34))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setPen(QColor("#FF8C97"))
        p.setFont(self._f)
        p.drawText(self.rect(), Qt.AlignCenter, self._texte)


class Panneau(QFrame):
    """Frosted-glass panel."""

    def __init__(self) -> None:
        super().__init__()
        self.setAttribute(Qt.WA_StyledBackground, False)

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        forme = theme.arrondi(r, theme.RAYON)
        p.fillPath(forme, theme.couleur(theme.ENCRE, 150))
        verre(p, forme, r)


def carte(titre: str | None = None, index: str = "") -> tuple[Panneau, QVBoxLayout]:
    cadre = Panneau()
    boite = QVBoxLayout(cadre)
    boite.setContentsMargins(22, 18, 22, 20)
    boite.setSpacing(12)
    if titre:
        ligne = QHBoxLayout()
        ligne.setSpacing(10)
        if index:
            ligne.addWidget(PuceIndex(index))
        etiquette = QLabel(titre)
        etiquette.setFont(theme.police(11.5, 650, titre=True))
        ligne.addWidget(etiquette)
        ligne.addWidget(LigneHUD(), 1)
        boite.addLayout(ligne)
    return cadre, boite


def separateur() -> QFrame:
    ligne = QFrame()
    ligne.setObjectName("separateur")
    return ligne


class LigneReglage(QWidget):
    """Label and help text on the left, control on the right."""

    def __init__(self, libelle: str, aide: str = "", controle: QWidget | None = None, retrait: int = 0) -> None:
        super().__init__()
        boite = QHBoxLayout(self)
        boite.setContentsMargins(retrait, 0, 0, 0)
        boite.setSpacing(14)
        textes = QVBoxLayout()
        textes.setSpacing(3)
        self.libelle = QLabel(libelle)
        self.libelle.setObjectName("libelle")
        self.libelle.setFont(theme.police(10, 600))
        self.libelle.setWordWrap(True)
        textes.addWidget(self.libelle)
        self.aide = QLabel(aide)
        self.aide.setObjectName("aide")
        self.aide.setWordWrap(True)
        self.aide.setVisible(bool(aide))
        textes.addWidget(self.aide)
        boite.addLayout(textes, 1)
        if controle is not None:
            boite.addWidget(controle, 0, Qt.AlignVCenter | Qt.AlignRight)
        self.controle = controle

    def setEnabled(self, actif: bool) -> None:  # noqa: N802 - Qt API
        super().setEnabled(actif)
        self.libelle.setStyleSheet("" if actif else f"color: {theme.GRIS_FAIBLE};")


class Led(QWidget):
    """Pulsing status orb."""

    def __init__(self, taille: int = 10) -> None:
        super().__init__()
        self._taille = taille
        self.setFixedSize(taille * 3 + 4, taille * 3 + 4)
        self._couleur = QColor(theme.GRIS)
        self._phase = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(1800)
        self._anim.setLoopCount(-1)
        self._anim.valueChanged.connect(self._tic)
        self._anim.start()

    def _tic(self, valeur) -> None:
        self._phase = float(valeur)
        self.update()

    def definir(self, hexa: str) -> None:
        self._couleur = QColor(hexa)
        self.update()

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        r = self._taille / 2
        lueur(p, c, r * 2.6, self._couleur, 90)
        anneau = r * (1.0 + 1.8 * self._phase)
        p.setPen(QPen(theme.couleur(self._couleur, round(160 * (1 - self._phase))), 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, anneau, anneau)
        p.setPen(Qt.NoPen)
        p.setBrush(self._couleur)
        p.drawEllipse(c, r, r)
        p.setBrush(QColor(255, 255, 255, 120))
        p.drawEllipse(c - QPointF(r * 0.3, r * 0.3), r * 0.35, r * 0.35)


class Balise(QWidget):
    """Status pill with a live dot."""

    def __init__(self, titre: str, sous_titre: str, couleur: str = theme.VERT) -> None:
        super().__init__()
        self._titre, self._sous_titre, self._couleur = titre, sous_titre, couleur
        self._f1 = theme.police(9.2, 700, titre=True)
        self._f2 = theme.police(8.2)
        largeur = max(QFontMetrics(self._f1).horizontalAdvance(titre), QFontMetrics(self._f2).horizontalAdvance(sous_titre))
        self.setFixedSize(largeur + 54, 46)

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QColor(self._couleur)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        forme = theme.arrondi(r, r.height() / 2)
        p.fillPath(forme, theme.couleur(self._couleur, 20))
        p.setPen(QPen(theme.couleur(self._couleur, 90), 1))
        p.drawPath(forme)
        point = QPointF(22, r.center().y())
        lueur(p, point, 11, c, 120)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(point, 4, 4)
        p.setPen(c)
        p.setFont(self._f1)
        p.drawText(QRectF(36, 6, r.width() - 40, 18), Qt.AlignLeft | Qt.AlignVCenter, self._titre)
        p.setPen(QColor(theme.GRIS))
        p.setFont(self._f2)
        p.drawText(QRectF(36, 22, r.width() - 40, 18), Qt.AlignLeft | Qt.AlignVCenter, self._sous_titre)


# ---------------------------------------------------------------- status
class EtapesEtat(QWidget):
    """Luminous progress track: Waiting → Match found → Agent select detected."""

    ETAPES = ("Waiting", "Match found", "Agent select detected")
    COULEURS = (theme.ACIER, theme.AMBRE, theme.VERT)

    def __init__(self) -> None:
        super().__init__()
        self._actif = -1
        self._incertain = False
        self.setFixedHeight(64)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def definir(self, index: int, incertain: bool = False) -> None:
        self._actif, self._incertain = index, incertain
        self.update()

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        w = float(self.width())
        marge = 74.0
        y = 18.0
        pas = (w - 2 * marge) / 2
        centres = [QPointF(marge + i * pas, y) for i in range(3)]
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawRoundedRect(QRectF(marge, y - 2, w - 2 * marge, 4), 2, 2)
        if self._actif > 0:
            fin = centres[self._actif].x()
            g = QLinearGradient(QPointF(marge, y), QPointF(fin, y))
            g.setColorAt(0.0, QColor(self.COULEURS[0]))
            g.setColorAt(1.0, QColor(theme.AMBRE if self._incertain else self.COULEURS[self._actif]))
            p.setBrush(QBrush(g))
            p.drawRoundedRect(QRectF(marge, y - 2, fin - marge, 4), 2, 2)
        for i, c in enumerate(centres):
            courant, passe = i == self._actif, i < self._actif
            col = QColor(theme.AMBRE if (courant and self._incertain) else self.COULEURS[i])
            if courant:
                lueur(p, c, 26, col, 130)
                p.setPen(QPen(col, 2, Qt.DashLine if self._incertain else Qt.SolidLine))
                p.setBrush(QColor(theme.ENCRE))
                p.drawEllipse(c, 10, 10)
                if not self._incertain:
                    p.setPen(Qt.NoPen)
                    p.setBrush(col)
                    p.drawEllipse(c, 6, 6)
            elif passe:
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawEllipse(c, 6, 6)
            else:
                p.setPen(QPen(QColor(255, 255, 255, 50), 1.5))
                p.setBrush(QColor(theme.ENCRE))
                p.drawEllipse(c, 6, 6)
            libelle = "Not confirmed" if (courant and self._incertain) else self.ETAPES[i]
            p.setFont(theme.police(9, 700 if courant else 500, titre=True))
            p.setPen(col if courant else (QColor(theme.CREME) if passe else QColor(theme.GRIS_FAIBLE)))
            p.drawText(QRectF(c.x() - 80, y + 16, 160, 22), Qt.AlignHCenter | Qt.AlignTop, libelle)


# ------------------------------------------------------------ favorite agent
def puce_role(p: QPainter, role: str, x: float, y: float) -> float:
    """Role chip (badge + name); returns its width."""
    role_col = QColor(COULEURS_ROLES.get(role, theme.ROUGE))
    f_role = theme.police(8.8, 700)
    p.setFont(f_role)
    largeur = QFontMetrics(f_role).horizontalAdvance(role) + 38
    puce = QRectF(x, y, largeur, 26)
    p.setPen(QPen(theme.couleur(role_col, 120), 1))
    p.setBrush(theme.couleur(role_col, 34))
    p.drawRoundedRect(puce, 13, 13)
    losange_role(p, role, QPointF(x + 14, y + 13), 7)
    p.setPen(role_col)
    p.drawText(puce.adjusted(26, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, role)
    return largeur


class ApercuAgent(QWidget):
    """Hero card for the favorite agent: official banner and portrait. Click to open the profile."""

    profil_demande = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._agent: Agent | None = None
        self._survol = False
        self.setFixedHeight(150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("See the agent's profile and abilities")

    def definir(self, agent: Agent | None) -> None:
        self._agent = agent
        self.update()

    def enterEvent(self, _evt) -> None:  # noqa: N802 - Qt API
        self._survol = True
        self.update()

    def leaveEvent(self, _evt) -> None:  # noqa: N802 - Qt API
        self._survol = False
        self.update()

    def mouseReleaseEvent(self, evt) -> None:  # noqa: N802 - Qt API
        if evt.button() == Qt.LeftButton and self.rect().contains(evt.position().toPoint()) and self._agent:
            self.profil_demande.emit()

    def paintEvent(self, _evt) -> None:
        if not self._agent:
            return
        a = self._agent
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        forme = theme.arrondi(r, theme.RAYON)
        base = QColor(a.couleur)
        ratio = max(self.devicePixelRatioF(), 2.0)

        avec_portrait = banniere.peindre(
            p, forme, r, a, hauteur_corps=r.height() * 2.7, x_tete=r.right() - min(150.0, r.width() * 0.24),
            haut=r.top() + 12, ratio=ratio, fondu=(0.42, 0.62),
        )
        if avec_portrait:
            x = r.left() + 24
        else:
            # no official portrait (agent added by hand): gradient, watermark and icon tile
            fond = QLinearGradient(r.topLeft(), r.topRight())
            fond.setColorAt(0.0, theme.couleur(base, 70))
            fond.setColorAt(0.55, theme.couleur(base, 18))
            fond.setColorAt(1.0, theme.couleur(base, 4))
            p.fillPath(forme, theme.couleur(theme.ENCRE, 170))
            p.fillPath(forme, QBrush(fond))
            p.save()
            p.setClipPath(forme)
            lueur(p, QPointF(76, r.center().y()), 120, base, 120)
            nom_filigrane(p, a.nom.upper(), r.right() - 10, r.bottom() + 18, 66, theme.couleur(base, 60))
            p.restore()
            taille = 108
            p.drawPixmap(22, round((self.height() - taille) / 2), pixmap_agent(a, taille, ratio))
            x = 22 + taille + 22
        verre(p, forme, r, 1.2 if self._survol else 0.9)

        p.setPen(QColor(theme.GRIS))
        p.setFont(theme.police(9, 600))
        p.drawText(QRectF(x, 24, 300, 18), Qt.AlignLeft | Qt.AlignVCenter, "Favorite agent")
        p.setPen(QColor(theme.CREME))
        p.setFont(theme.police(30, 800, titre=True, espacement=-0.5))
        p.drawText(QRectF(x, 42, self.width() - x - 16, 52), Qt.AlignLeft | Qt.AlignVCenter, a.nom)
        largeur_role = puce_role(p, a.role, x, 100)

        # "Profile" affordance
        f_lien = theme.police(8.8, 700)
        p.setFont(f_lien)
        texte = "Profile  \u203a"
        lien = QRectF(x + largeur_role + 8, 100, QFontMetrics(f_lien).horizontalAdvance(texte) + 26, 26)
        p.setPen(QPen(QColor(255, 255, 255, 90 if self._survol else 46), 1))
        p.setBrush(QColor(255, 255, 255, 30 if self._survol else 14))
        p.drawRoundedRect(lien, 13, 13)
        p.setPen(QColor(theme.CREME) if self._survol else QColor("#C2CADA"))
        p.drawText(lien, Qt.AlignCenter, texte)


# ------------------------------------------------------------ agent grid
class DelegueAgent(QStyledItemDelegate):
    """Agent tile: rounded portrait, clean name, gradient ring and glow when selected."""

    TAILLE = QSize(92, 104)

    def __init__(self, agents: dict[str, Agent], parent=None) -> None:
        super().__init__(parent)
        self._agents = agents

    def sizeHint(self, _option, _index) -> QSize:
        return self.TAILLE

    def paint(self, p: QPainter, option, index) -> None:
        agent = self._agents.get(index.data(Qt.UserRole))
        if agent is None:
            return
        p.save()
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(option.rect).adjusted(3, 3, -3, -3)
        choisi = bool(option.state & QStyle.State_Selected)
        survol = bool(option.state & QStyle.State_MouseOver)
        taille = 60
        icone = QRectF(r.center().x() - taille / 2, r.top() + 6, taille, taille)
        if choisi:
            lueur(p, icone.center(), 52, QColor(theme.ROUGE), 120)
        elif survol:
            p.fillPath(theme.arrondi(r, 16), QColor(255, 255, 255, 14))
        ratio = max(option.widget.devicePixelRatioF() if option.widget else 1.0, 2.0)
        p.drawPixmap(icone.toRect(), pixmap_agent(agent, taille, ratio))
        if choisi:
            anneau = icone.adjusted(-4, -4, 4, 4)
            p.setPen(QPen(QBrush(theme.degrade_accent(anneau)), 2.4))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(anneau, taille * 0.3 + 4, taille * 0.3 + 4)
            centre = QPointF(anneau.right() - 3, anneau.top() + 3)
            p.setPen(QPen(QColor(theme.ENCRE), 2))
            p.setBrush(QBrush(theme.degrade_accent(QRectF(centre.x() - 9, centre.y() - 9, 18, 18))))
            p.drawEllipse(centre, 9, 9)
            p.setPen(QPen(QColor("white"), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(QPolygonF([centre + QPointF(-4, 0), centre + QPointF(-1, 3), centre + QPointF(4, -3)]))
        p.setFont(theme.police(9, 700 if choisi else 600, titre=True))
        p.setPen(QColor("white") if choisi else (QColor(theme.CREME) if survol else QColor("#C2CADA")))
        p.drawText(QRectF(r.left(), icone.bottom() + 8, r.width(), 20), Qt.AlignHCenter | Qt.AlignVCenter, agent.nom)
        p.restore()


# ------------------------------------------------------------------ background
class FondTactique(QWidget):
    """Window background: deep night gradient, aurora glows and a faint dot grid."""

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        fond = QLinearGradient(QPointF(0, 0), QPointF(w, h))
        fond.setColorAt(0.0, QColor("#0A0E1A"))
        fond.setColorAt(1.0, QColor(theme.ENCRE))
        p.fillRect(self.rect(), QBrush(fond))
        lueur(p, QPointF(w * 0.08, h * 0.02), max(w, h) * 0.55, QColor(theme.ROUGE), 46)
        lueur(p, QPointF(w * 0.95, h * 0.35), max(w, h) * 0.45, QColor(theme.CYAN), 26)
        lueur(p, QPointF(w * 0.55, h * 1.05), max(w, h) * 0.5, QColor(theme.VIOLET), 30)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 10))
        pas = 28
        for x in range(pas // 2, int(w), pas):
            for y in range(pas // 2, int(h), pas):
                p.drawEllipse(QPointF(x, y), 0.8, 0.8)
