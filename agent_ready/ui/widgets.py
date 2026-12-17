"""Composants d'interface « Protocole »."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPointF, QPropertyAnimation, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen, QPolygonF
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
from . import theme
from .icones import hachures, losange_role, pixmap_agent


# ------------------------------------------------------------------ outils
def crochets(p: QPainter, r: QRectF, longueur: float, couleur: QColor, epaisseur: float = 2.0,
             coins: str = "hg hd bd bg") -> None:
    """Crochets de visée dans les coins d'un rectangle."""
    p.setPen(QPen(couleur, epaisseur, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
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
    """Grand nom en contour, en filigrane, aligné à droite."""
    f = theme.police(taille, 900, titre=True)
    largeur = QFontMetrics(f).horizontalAdvance(texte)
    chemin = QPainterPath()
    chemin.addText(QPointF(droite - largeur, bas), f, texte)
    p.setPen(QPen(couleur, 1.2))
    p.setBrush(Qt.NoBrush)
    p.drawPath(chemin)


# ------------------------------------------------------------- interrupteur
class Interrupteur(QAbstractButton):
    """Interrupteur on/off anguleux et animé."""

    def __init__(self, parent: QWidget | None = None, petit: bool = False) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self._l, self._h = (38, 18) if petit else (46, 22)
        self.setFixedSize(self._l, self._h)
        self._pos = 0.0
        self._anim = QPropertyAnimation(self, b"position", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._animer)

    def definir(self, coche: bool) -> None:
        """Change l'état sans émettre de signal ni d'animation."""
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
        return QSize(self._l, self._h)

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self._pos
        actif = self.isEnabled()
        piste = QRectF(0.5, 0.5, self._l - 1, self._h - 1)
        forme = theme.chanfrein(piste, 5, "hd bg")
        p.setPen(QPen(theme.melange(theme.TRAIT_FORT, theme.ROUGE, t), 1))
        fond = theme.melange(theme.CHAMP, theme.ROUGE, t)
        if not actif:
            fond.setAlpha(110)
        p.setBrush(fond)
        p.drawPath(forme)
        c = self._h - 8
        x = 4 + t * (self._l - c - 8)
        curseur = theme.melange(theme.GRIS, theme.CREME, t)
        if not actif:
            curseur.setAlpha(120)
        p.setPen(Qt.NoPen)
        p.setBrush(curseur)
        p.drawRect(QRectF(x, 4, c, c))


# ------------------------------------------------------------------ boutons
class BoutonTactique(QPushButton):
    """Bouton chanfreiné en majuscules. variante : primaire | secondaire | danger."""

    def __init__(self, texte: str, variante: str = "secondaire", parent: QWidget | None = None) -> None:
        super().__init__(texte, parent)
        self.variante = variante
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(theme.police(9.2, 700, titre=True, espacement=1.3))
        self.setMinimumHeight(36)
        self.setAttribute(Qt.WA_Hover)

    def sizeHint(self) -> QSize:
        largeur = QFontMetrics(self.font()).horizontalAdvance(self.text().upper())
        return QSize(largeur + 40, 36)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        survol = self.underMouse() and self.isEnabled()
        appui = self.isDown()
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        forme = theme.chanfrein(r, 9, "hd bg")
        texte = QColor(theme.CREME)
        if not self.isEnabled():
            p.setPen(QPen(QColor(theme.TRAIT), 1))
            p.setBrush(Qt.NoBrush)
            texte = QColor(theme.GRIS_FAIBLE)
        elif self.variante == "primaire":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#FF5E6B") if survol else QColor(theme.ROUGE_SOMBRE if appui else theme.ROUGE))
            texte = QColor("white")
        elif self.variante == "danger":
            p.setPen(QPen(QColor(theme.ROUGE if survol else theme.ROUGE_SOMBRE), 1))
            p.setBrush(QColor(theme.ROUGE) if survol else theme.couleur(theme.ROUGE, 18))
            texte = QColor("white") if survol else QColor("#FF7A86")
        else:
            p.setPen(QPen(QColor(theme.CREME) if survol else theme.couleur(theme.CREME, 90), 1))
            p.setBrush(theme.couleur(theme.CREME, 20) if survol else QColor(theme.NUIT_2))
        p.drawPath(forme)
        if self.variante != "primaire" and self.isEnabled():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.ROUGE if self.variante == "danger" else theme.CREME))
            p.drawRect(QRectF(r.left() + 6, r.bottom() - 4, 3, 3))
        p.setPen(texte)
        p.setFont(self.font())
        p.drawText(self.rect(), Qt.AlignCenter, self.text().upper())


# ------------------------------------------------------------------ panneaux
class LigneHUD(QWidget):
    """Filet horizontal terminé par une petite graduation."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(12)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        y = self.height() / 2
        p.setPen(QPen(QColor(theme.TRAIT), 1))
        p.drawLine(QPointF(8, y), QPointF(self.width() - 14, y))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.TRAIT_FORT))
        for i in range(3):
            p.drawRect(QRectF(self.width() - 10 + i * 4, y - 2, 2, 4))


class Panneau(QFrame):
    """Panneau chanfreiné avec crochets de visée."""

    def __init__(self) -> None:
        super().__init__()
        self.setAttribute(Qt.WA_StyledBackground, False)

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        forme = theme.chanfrein(r, 16, "hd bg")
        p.setPen(QPen(QColor(theme.TRAIT), 1))
        p.setBrush(theme.couleur(theme.NUIT, 236))
        p.drawPath(forme)
        crochets(p, r, 10, QColor(theme.TRAIT_FORT), 2, "hg bd")


def carte(titre: str | None = None, index: str = "") -> tuple[Panneau, QVBoxLayout]:
    cadre = Panneau()
    boite = QVBoxLayout(cadre)
    boite.setContentsMargins(20, 16, 20, 18)
    boite.setSpacing(12)
    if titre:
        ligne = QHBoxLayout()
        ligne.setSpacing(8)
        if index:
            num = QLabel(index)
            num.setFont(theme.police(8.5, 700, chiffres=True))
            num.setStyleSheet(f"color: {theme.ROUGE};")
            ligne.addWidget(num)
        etiquette = QLabel(titre.upper())
        etiquette.setFont(theme.police(10, 700, titre=True, espacement=1.8))
        ligne.addWidget(etiquette)
        ligne.addWidget(LigneHUD(), 1)
        boite.addLayout(ligne)
    return cadre, boite


def separateur() -> QFrame:
    ligne = QFrame()
    ligne.setObjectName("separateur")
    return ligne


class LigneReglage(QWidget):
    """Libellé + aide à gauche, contrôle à droite."""

    def __init__(self, libelle: str, aide: str = "", controle: QWidget | None = None, retrait: int = 0) -> None:
        super().__init__()
        boite = QHBoxLayout(self)
        boite.setContentsMargins(retrait, 0, 0, 0)
        boite.setSpacing(12)
        textes = QVBoxLayout()
        textes.setSpacing(2)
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

    def setEnabled(self, actif: bool) -> None:  # noqa: N802 - API Qt
        super().setEnabled(actif)
        self.libelle.setStyleSheet("" if actif else f"color: {theme.GRIS_FAIBLE};")


class Led(QWidget):
    """Petit voyant carré."""

    def __init__(self, taille: int = 10) -> None:
        super().__init__()
        self.setFixedSize(taille + 8, taille + 8)
        self._couleur = QColor(theme.GRIS)

    def definir(self, hexa: str) -> None:
        self._couleur = QColor(hexa)
        self.update()

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        halo = QColor(self._couleur)
        halo.setAlpha(50)
        p.fillRect(QRectF(0, 0, self.width(), self.height()), halo)
        p.fillRect(QRectF(4, 4, self.width() - 8, self.height() - 8), self._couleur)


class Balise(QWidget):
    """Badge « hors ligne » chanfreiné."""

    def __init__(self, titre: str, sous_titre: str, couleur: str = theme.VERT) -> None:
        super().__init__()
        self._titre, self._sous_titre, self._couleur = titre, sous_titre, couleur
        self._f1 = theme.police(9, 800, titre=True, espacement=1.6)
        self._f2 = theme.police(8, 600, titre=True, espacement=1.0)
        largeur = max(QFontMetrics(self._f1).horizontalAdvance(titre), QFontMetrics(self._f2).horizontalAdvance(sous_titre))
        self.setFixedSize(largeur + 48, 42)

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QColor(self._couleur)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        forme = theme.chanfrein(r, 9, "hd bg")
        p.setPen(QPen(theme.couleur(self._couleur, 120), 1))
        p.setBrush(theme.couleur(self._couleur, 16))
        p.drawPath(forme)
        p.fillRect(QRectF(14, 15, 8, 8), c)
        p.setPen(c)
        p.setFont(self._f1)
        p.drawText(QRectF(32, 5, r.width() - 36, 18), Qt.AlignLeft | Qt.AlignVCenter, self._titre)
        p.setPen(QColor(theme.GRIS))
        p.setFont(self._f2)
        p.drawText(QRectF(32, 21, r.width() - 36, 16), Qt.AlignLeft | Qt.AlignVCenter, self._sous_titre)


# ---------------------------------------------------------------- état
class EtapesEtat(QWidget):
    """Barre à chevrons : EN ATTENTE ▸ MATCH TROUVÉ ▸ SÉLECTION DÉTECTÉE."""

    ETAPES = ("En attente", "Match trouvé", "Sélection détectée")
    COULEURS = (theme.ACIER, theme.AMBRE, theme.VERT)

    def __init__(self) -> None:
        super().__init__()
        self._actif = -1
        self._incertain = False
        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def definir(self, index: int, incertain: bool = False) -> None:
        self._actif, self._incertain = index, incertain
        self.update()

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        h = self.height() - 2
        ecart, pointe = 4.0, 11.0
        poids = (0.92, 1.0, 1.3)  # le dernier libellé est le plus long
        utile = self.width() - 2 * ecart
        x_debut = 0.0
        for i in range(3):
            largeur = utile * poids[i] / sum(poids)
            x0 = x_debut
            x1 = x0 + largeur
            x_debut = x1 + ecart
            pts = [QPointF(x0, 1), QPointF(x1 - (pointe if i < 2 else 0), 1)]
            if i < 2:
                pts.append(QPointF(x1, 1 + h / 2))
            pts += [QPointF(x1 - (pointe if i < 2 else 0), 1 + h), QPointF(x0, 1 + h)]
            if i > 0:
                pts.append(QPointF(x0 + pointe, 1 + h / 2))
            forme = QPainterPath()
            forme.addPolygon(QPolygonF(pts))
            forme.closeSubpath()

            col = QColor(self.COULEURS[i])
            courant, passe = i == self._actif, i < self._actif
            libelle = self.ETAPES[i]
            if courant and self._incertain:
                p.setPen(QPen(QColor(theme.AMBRE), 1))
                p.setBrush(theme.couleur(theme.AMBRE, 22))
                p.drawPath(forme)
                hachures(p, forme, theme.couleur(theme.AMBRE, 70), 7, 1.4)
                couleur_txt, libelle = QColor(theme.AMBRE), "Non confirmé"
            elif courant:
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawPath(forme)
                couleur_txt = QColor(theme.ENCRE)
            elif passe:
                p.setPen(QPen(theme.couleur(self.COULEURS[i], 140), 1))
                p.setBrush(theme.couleur(self.COULEURS[i], 28))
                p.drawPath(forme)
                couleur_txt = QColor(col)
            else:
                p.setPen(QPen(QColor(theme.TRAIT), 1))
                p.setBrush(theme.couleur(theme.CHAMP, 160))
                p.drawPath(forme)
                couleur_txt = QColor(theme.GRIS_FAIBLE)

            gauche = x0 + (pointe if i > 0 else 0) + 4
            droite = x1 - (pointe if i < 2 else 0) - 4
            zone = QRectF(gauche, 1, droite - gauche, h)
            # Ajuste : index + libellé, puis libellé seul, puis taille réduite.
            choix = None
            for texte in (f"0{i + 1}  {libelle.upper()}", libelle.upper()):
                for taille in (8.8, 8.2, 7.6, 7.0):
                    f = theme.police(taille, 800, titre=True, espacement=0.8 if taille > 8 else 0.4)
                    if QFontMetrics(f).horizontalAdvance(texte) <= zone.width():
                        choix = (texte, f)
                        break
                if choix:
                    break
            texte, f = choix or (libelle.upper(), theme.police(6.8, 800, titre=True))
            p.setFont(f)
            p.setPen(couleur_txt)
            p.drawText(zone, Qt.AlignCenter, texte)


# ------------------------------------------------------------ agent choisi
class ApercuAgent(QWidget):
    """Fiche de l'agent préféré dans la fenêtre principale."""

    def __init__(self) -> None:
        super().__init__()
        self._agent: Agent | None = None
        self.setFixedHeight(124)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def definir(self, agent: Agent | None) -> None:
        self._agent = agent
        self.update()

    def paintEvent(self, _evt) -> None:
        if not self._agent:
            return
        a = self._agent
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        forme = theme.chanfrein(r, 18, "hd bg")
        degrade_fond = theme.melange(a.couleur, theme.NUIT, 0.8)
        p.setPen(QPen(QColor(theme.TRAIT_FORT), 1))
        p.setBrush(degrade_fond)
        p.drawPath(forme)
        # hachures et nom géant en filigrane, côté droit
        droite = QPainterPath()
        droite.addRect(QRectF(r.width() * 0.55, 0, r.width() * 0.45, r.height()))
        hachures(p, forme.intersected(droite), theme.couleur(a.couleur, 34), 9, 1.2)
        p.save()
        p.setClipPath(forme)
        nom_filigrane(p, a.nom.upper(), r.right() - 14, r.bottom() + 12, 54, theme.couleur(a.couleur, 70))
        p.restore()
        crochets(p, r.adjusted(4, 4, -4, -4), 12, QColor(theme.ROUGE), 2, "hg bd")

        taille = 84
        y_icone = round((self.height() - taille) / 2)
        p.drawPixmap(20, y_icone, pixmap_agent(a, taille, max(self.devicePixelRatioF(), 2.0)))
        x = 20 + taille + 18
        p.fillRect(QRectF(x, 22, 3, 12), QColor(theme.ROUGE))
        p.setPen(QColor(theme.GRIS))
        p.setFont(theme.police(8.5, 700, titre=True, espacement=2.0))
        p.drawText(QRectF(x + 9, 19, 300, 18), Qt.AlignLeft | Qt.AlignVCenter, "AGENT PRÉFÉRÉ")
        p.setPen(QColor(theme.CREME))
        p.setFont(theme.police(27, 800, titre=True, espacement=1.0))
        p.drawText(QRectF(x, 36, self.width() - x - 16, 44), Qt.AlignLeft | Qt.AlignVCenter, a.nom.upper())

        role_col = QColor(COULEURS_ROLES.get(a.role, theme.ROUGE))
        f_role = theme.police(8.3, 800, titre=True, espacement=1.4)
        p.setFont(f_role)
        largeur_role = QFontMetrics(f_role).horizontalAdvance(a.role.upper()) + 34
        puce = QRectF(x, 84, largeur_role, 22)
        p.setPen(QPen(theme.couleur(COULEURS_ROLES.get(a.role, theme.ROUGE), 150), 1))
        p.setBrush(theme.couleur(COULEURS_ROLES.get(a.role, theme.ROUGE), 30))
        p.drawPath(theme.chanfrein(puce, 6, "hd bg"))
        losange_role(p, a.role, QPointF(x + 12, 95), 7)
        p.setPen(role_col)
        p.drawText(puce.adjusted(22, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, a.role.upper())


# ------------------------------------------------------------ grille d'agents
class DelegueAgent(QStyledItemDelegate):
    """Tuile d'agent : icône chanfreinée, nom condensé, crochets rouges si choisi."""

    TAILLE = QSize(90, 96)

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
        if choisi:
            p.setPen(Qt.NoPen)
            p.setBrush(theme.couleur(theme.ROUGE, 26))
            p.drawPath(theme.chanfrein(r, 10, "hd bg"))
            crochets(p, r, 11, QColor(theme.ROUGE), 2)
        elif survol:
            p.setPen(QPen(QColor(theme.TRAIT_FORT), 1))
            p.setBrush(QColor(theme.NUIT_2))
            p.drawPath(theme.chanfrein(r, 10, "hd bg"))
        taille = 56
        ratio = max(option.widget.devicePixelRatioF() if option.widget else 1.0, 2.0)
        p.drawPixmap(QRect(round(r.center().x() - taille / 2), round(r.top() + 6), taille, taille),
                     pixmap_agent(agent, taille, ratio))
        p.setFont(theme.police(8.6, 800 if choisi else 700, titre=True, espacement=1.0))
        p.setPen(QColor(theme.ROUGE if choisi else (theme.CREME if survol else "#C3CAD1")))
        p.drawText(QRectF(r.left(), r.top() + 64, r.width(), 20), Qt.AlignHCenter | Qt.AlignVCenter,
                   agent.nom.upper())
        p.restore()


# ------------------------------------------------------------------ fond
class FondTactique(QWidget):
    """Fond de fenêtre : encre, grille fine, bande hachurée et filet rouge."""

    def paintEvent(self, _evt) -> None:
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(theme.ENCRE))
        p.setPen(QPen(theme.couleur(theme.TRAIT, 70), 1))
        pas = 40
        for x in range(0, w, pas):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, pas):
            p.drawLine(0, y, w, y)
        p.setRenderHint(QPainter.Antialiasing)
        # bande hachurée en haut à droite
        bande = QPainterPath()
        bande.addPolygon(QPolygonF([QPointF(w - 330, 0), QPointF(w, 0), QPointF(w, 26), QPointF(w - 304, 26)]))
        bande.closeSubpath()
        hachures(p, bande, theme.couleur(theme.ROUGE, 60), 9, 2)
        # filet rouge en haut à gauche
        p.fillRect(QRectF(0, 0, 160, 3), QColor(theme.ROUGE))
        p.fillRect(QRectF(164, 0, 18, 3), theme.couleur(theme.ROUGE, 120))
        # graduations en bas
        p.setPen(QPen(theme.couleur(theme.TRAIT_FORT, 160), 1))
        for x in range(22, w - 22, 10):
            p.drawLine(x, h - 4, x, h - (8 if x % 50 == 2 else 6))
