"""Agent profile: banner, description and abilities (icon, default key, name, description)."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from ..agents import Agent
from ..profils import Competence, Profil, profil
from . import banniere, theme
from .icones import pixmap_agent
from .widgets import BoutonTactique, puce_role, verre


class EnteteProfil(QWidget):
    """Banner header: portrait, role, name and description."""

    def __init__(self, agent: Agent, fiche: Profil | None) -> None:
        super().__init__()
        self._agent = agent
        self._fiche = fiche
        self.setMinimumHeight(268)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, _evt) -> None:
        a = self._agent
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        forme = theme.arrondi(r, theme.RAYON)
        ratio = max(self.devicePixelRatioF(), 2.0)
        x = r.left() + 28
        if not banniere.peindre(p, forme, r, a, hauteur_corps=r.height() * 2.1,
                                x_tete=r.right() - min(170.0, r.width() * 0.26), haut=r.top() + 16,
                                ratio=ratio, fondu=(0.5, 0.66), opacite_typo=0.16):
            p.fillPath(forme, theme.couleur(theme.ENCRE, 200))
            fond = QLinearGradient(r.topLeft(), r.topRight())
            fond.setColorAt(0.0, theme.couleur(a.couleur, 60))
            fond.setColorAt(1.0, theme.couleur(a.couleur, 6))
            p.fillPath(forme, QBrush(fond))
            p.drawPixmap(round(r.right() - 150), 40, pixmap_agent(a, 120, ratio))
        verre(p, forme, r, 1.0)

        largeur = r.width() * 0.6 - 28
        p.setPen(QColor(theme.GRIS))
        p.setFont(theme.police(9, 700, titre=True, espacement=1.8))
        p.drawText(QRectF(x, 26, largeur, 18), Qt.AlignLeft | Qt.AlignVCenter, "AGENT PROFILE")
        p.setPen(QColor(theme.CREME))
        p.setFont(theme.police(36, 800, titre=True, espacement=-0.6))
        p.drawText(QRectF(x, 44, largeur, 60), Qt.AlignLeft | Qt.AlignVCenter, a.nom)
        puce_role(p, a.role, x, 108)
        texte = self._fiche.description if self._fiche else "No profile available for this agent yet."
        p.setPen(QColor("#D3D9E3"))
        p.setFont(theme.police(9.6))
        p.drawText(QRectF(x, 148, largeur, r.bottom() - 148 - 18), Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, texte)


@lru_cache(maxsize=256)
def pixmap_competence(chemin: str, couleur: str, taille: int, ratio: float) -> QPixmap:
    """Ability icon (white artwork) on a tile in the agent's color."""
    px = QPixmap(round(taille * ratio), round(taille * ratio))
    px.setDevicePixelRatio(ratio)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    r = QRectF(0.5, 0.5, taille - 1, taille - 1)
    forme = theme.arrondi(r, taille * 0.26)
    fond = QLinearGradient(r.topLeft(), r.bottomRight())
    fond.setColorAt(0.0, theme.couleur(couleur, 120))
    fond.setColorAt(1.0, theme.couleur(theme.melange(couleur, theme.ENCRE, 0.7), 200))
    p.fillPath(forme, QBrush(fond))
    verre(p, forme, r, 1.4)
    if chemin:
        icone = QPixmap(chemin)
        if not icone.isNull():
            cote = taille * 0.64
            icone = icone.scaled(round(cote * ratio), round(cote * ratio), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            icone.setDevicePixelRatio(ratio)
            p.drawPixmap(QPointF((taille - icone.width() / ratio) / 2, (taille - icone.height() / ratio) / 2), icone)
    p.end()
    return px


class LigneCompetence(QWidget):
    def __init__(self, competence: Competence, couleur: str) -> None:
        super().__init__()
        ligne = QHBoxLayout(self)
        ligne.setContentsMargins(4, 10, 4, 10)
        ligne.setSpacing(16)
        icone = QLabel()
        icone.setPixmap(pixmap_competence(str(competence.icone or ""), couleur, 56, 2.0))
        icone.setFixedSize(56, 56)
        ligne.addWidget(icone, 0, Qt.AlignTop)

        textes = QVBoxLayout()
        textes.setSpacing(4)
        titre = QHBoxLayout()
        titre.setSpacing(10)
        touche = QLabel(competence.touche.upper())
        touche.setFont(theme.police(8.4, 800, chiffres=competence.touche != "Passive"))
        touche.setStyleSheet(
            f"color: {theme.CREME}; background: rgba(255,255,255,0.07); border: 1px solid {theme.TRAIT_FORT};"
            "border-radius: 6px; padding: 1px 7px;"
        )
        titre.addWidget(touche, 0, Qt.AlignVCenter)
        nom = QLabel(competence.nom.upper())
        nom.setFont(theme.police(11, 800, titre=True, espacement=0.6))
        titre.addWidget(nom, 0, Qt.AlignVCenter)
        titre.addStretch(1)
        textes.addLayout(titre)
        description = QLabel(competence.description)
        description.setObjectName("aide")
        description.setWordWrap(True)
        description.setTextInteractionFlags(Qt.TextSelectableByMouse)
        textes.addWidget(description)
        ligne.addLayout(textes, 1)


class DialogueProfil(QDialog):
    """Opened from the favorite agent card or by double-clicking an agent in the grid."""

    def __init__(self, agent: Agent, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from ..portraits import MENTION_RIOT

        fiche = profil(agent.nom)
        self.setWindowTitle(f"{agent.nom} — Agent profile")
        self.setMinimumSize(640, 560)
        self.resize(760, 740)
        boite = QVBoxLayout(self)
        boite.setContentsMargins(18, 18, 18, 14)
        boite.setSpacing(12)
        boite.addWidget(EnteteProfil(agent, fiche))

        surtitre = QLabel("ABILITIES")
        surtitre.setFont(theme.police(8.6, 800, titre=True, espacement=2.4))
        surtitre.setStyleSheet(f"color: {theme.ROUGE}; padding-left: 6px;")
        boite.addWidget(surtitre)

        defile = QScrollArea()
        defile.setWidgetResizable(True)
        defile.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        contenu = QWidget()
        liste = QVBoxLayout(contenu)
        liste.setContentsMargins(6, 0, 10, 0)
        liste.setSpacing(0)
        couleur = agent.couleur
        competences = fiche.competences if fiche else ()
        for i, c in enumerate(competences):
            if i:
                trait = QWidget()
                trait.setFixedHeight(1)
                trait.setStyleSheet(f"background: {theme.TRAIT};")
                liste.addWidget(trait)
            liste.addWidget(LigneCompetence(c, couleur))
        if not competences:
            vide = QLabel("Abilities aren't available for this agent yet. They are added by the weekly check "
                          "for new agents (Advanced tools).")
            vide.setObjectName("aide")
            vide.setWordWrap(True)
            liste.addWidget(vide)
        liste.addStretch(1)
        defile.setWidget(contenu)
        boite.addWidget(defile, 1)

        bas = QHBoxLayout()
        mention = QLabel("Agent artwork and texts © Riot Games. Unofficial project, not endorsed by Riot Games. "
                         "Default keys shown.")
        mention.setObjectName("faible")
        mention.setWordWrap(True)
        mention.setToolTip(MENTION_RIOT)
        bas.addWidget(mention, 1)
        fermer = BoutonTactique("Close", "secondaire")
        fermer.clicked.connect(self.accept)
        bas.addWidget(fermer)
        boite.addLayout(bas)
