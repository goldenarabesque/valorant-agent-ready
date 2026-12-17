"""Direction artistique « Protocole » : interface d'opérateur tactique.

- Encre marine + rouge signal + crème os, vert de confirmation, ambre pour l'incertain.
- Aucun arrondi : coins chanfreinés, filets fins, crochets de visée, hachures.
- Typographie condensée en majuscules espacées (Bahnschrift, incluse dans Windows).
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QPainterPath

# ---------------------------------------------------------------- palette
ENCRE = "#0A1016"          # fond de la fenêtre
NUIT = "#0F1923"           # panneaux
NUIT_2 = "#15222E"         # survol, éléments en relief
CHAMP = "#09121A"          # champs de saisie
TRAIT = "#213140"          # filets
TRAIT_FORT = "#364A5C"
CREME = "#ECE8E1"          # texte principal
GRIS = "#8E99A4"           # texte secondaire
GRIS_FAIBLE = "#56636F"
ROUGE = "#FF4655"          # rouge signal
ROUGE_SOMBRE = "#BD3944"
VERT = "#1FD8A4"           # confirmé
AMBRE = "#F2B33D"          # match trouvé / incertain
ACIER = "#6CB4EE"          # en attente

# Alias utilisés dans le reste du code
FOND, SURFACE, SURFACE_2 = ENCRE, NUIT, NUIT_2
BORDURE, BORDURE_FORTE = TRAIT, TRAIT_FORT
TEXTE, TEXTE_DOUX, TEXTE_FAIBLE = CREME, GRIS, GRIS_FAIBLE
ACCENT, SUCCES, ALERTE, INFO = ROUGE, VERT, AMBRE, ACIER

POLICE_TITRE = [
    "Bahnschrift SemiCondensed", "Bahnschrift Condensed", "Bahnschrift",
    "Roboto Condensed", "DejaVu Sans Condensed", "Segoe UI",
]
POLICE_TEXTE = ["Segoe UI Variable Text", "Segoe UI", "Roboto", "DejaVu Sans"]
POLICE_CHIFFRES = ["Cascadia Mono", "Consolas", "DejaVu Sans Mono"]


def police(taille: float, gras: int = QFont.Weight.Normal, titre: bool = False,
           espacement: float = 0.0, chiffres: bool = False) -> QFont:
    f = QFont()
    f.setFamilies(POLICE_CHIFFRES if chiffres else (POLICE_TITRE if titre else POLICE_TEXTE))
    f.setPointSizeF(taille)
    f.setWeight(QFont.Weight(gras))
    if titre:
        f.setStretch(QFont.SemiCondensed)
    if espacement:
        f.setLetterSpacing(QFont.AbsoluteSpacing, espacement)
    return f


def couleur(hexa: str, alpha: int = 255) -> QColor:
    c = QColor(hexa)
    c.setAlpha(alpha)
    return c


def melange(a: str | QColor, b: str | QColor, t: float) -> QColor:
    ca, cb = QColor(a), QColor(b)
    return QColor(
        round(ca.red() + (cb.red() - ca.red()) * t),
        round(ca.green() + (cb.green() - ca.green()) * t),
        round(ca.blue() + (cb.blue() - ca.blue()) * t),
    )


def chanfrein(r: QRectF, c: float, coins: str = "hd bg") -> QPainterPath:
    """Rectangle aux coins coupés. coins : hg (haut gauche), hd, bd, bg."""
    hg, hd, bd, bg = ("hg" in coins) * c, ("hd" in coins) * c, ("bd" in coins) * c, ("bg" in coins) * c
    p = QPainterPath(QPointF(r.left() + hg, r.top()))
    p.lineTo(r.right() - hd, r.top())
    p.lineTo(r.right(), r.top() + hd)
    p.lineTo(r.right(), r.bottom() - bd)
    p.lineTo(r.right() - bd, r.bottom())
    p.lineTo(r.left() + bg, r.bottom())
    p.lineTo(r.left(), r.bottom() - bg)
    p.lineTo(r.left(), r.top() + hg)
    p.closeSubpath()
    return p


FEUILLE = f"""
* {{ outline: 0; }}
QWidget {{ color: {CREME}; }}
QMainWindow, QDialog {{ background: {ENCRE}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QToolTip {{ background: {NUIT_2}; color: {CREME}; border: 1px solid {TRAIT_FORT}; padding: 6px; }}

#libelle {{ color: {CREME}; }}
#aide {{ color: {GRIS}; font-size: 8.8pt; }}
#faible {{ color: {GRIS_FAIBLE}; font-size: 8.3pt; }}
#separateur {{ background: {TRAIT}; max-height: 1px; min-height: 1px; border: none; }}

QLineEdit {{
    background: {CHAMP}; border: 1px solid {TRAIT}; border-bottom: 2px solid {TRAIT_FORT};
    border-radius: 0; padding: 8px 12px; selection-background-color: {ROUGE};
}}
QLineEdit:focus {{ border-bottom: 2px solid {ROUGE}; }}

QPushButton {{
    background: {NUIT_2}; border: 1px solid {TRAIT_FORT}; border-radius: 0;
    padding: 8px 14px; color: {CREME};
}}
QPushButton:hover {{ border-color: {CREME}; }}
QPushButton:disabled {{ color: {GRIS_FAIBLE}; border-color: {TRAIT}; }}
QPushButton#onglet {{
    background: transparent; border: none; border-bottom: 2px solid transparent;
    border-radius: 0; padding: 6px 4px; margin-right: 12px; color: {GRIS};
    font-size: 9pt; font-weight: 600; letter-spacing: 1.2px;
}}
QPushButton#onglet:hover {{ color: {CREME}; }}
QPushButton#onglet:checked {{ color: {CREME}; border-bottom: 2px solid {ROUGE}; }}
QPushButton#lien {{
    background: transparent; border: none; color: {GRIS}; padding: 4px 2px;
    font-size: 8.6pt; font-weight: 600; letter-spacing: 1.2px;
}}
QPushButton#lien:hover {{ color: {CREME}; text-decoration: underline; }}

QListWidget {{ background: transparent; border: none; }}

QComboBox {{
    background: {CHAMP}; border: 1px solid {TRAIT_FORT}; border-radius: 0;
    padding: 5px 10px; min-width: 112px; color: {CREME};
}}
QComboBox:hover {{ border-color: {CREME}; }}
QComboBox:disabled {{ color: {GRIS_FAIBLE}; border-color: {TRAIT}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {NUIT_2}; border: 1px solid {TRAIT_FORT}; selection-background-color: {ROUGE};
    selection-color: white; padding: 2px;
}}

QSpinBox {{
    background: {CHAMP}; border: 1px solid {TRAIT_FORT}; border-radius: 0; padding: 4px 8px; color: {CREME};
}}
QSpinBox:hover {{ border-color: {CREME}; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 16px; border: none; background: transparent; }}

QRadioButton {{ spacing: 10px; color: {CREME}; }}
QRadioButton::indicator {{ width: 12px; height: 12px; border: 2px solid {TRAIT_FORT}; background: {CHAMP}; }}
QRadioButton::indicator:hover {{ border-color: {CREME}; }}
QRadioButton::indicator:checked {{ border: 2px solid {ROUGE}; background: {ROUGE}; }}

QPlainTextEdit {{
    background: {CHAMP}; border: 1px solid {TRAIT}; border-left: 2px solid {ROUGE}; border-radius: 0; padding: 6px;
    font-family: "Cascadia Mono", Consolas, "DejaVu Sans Mono", monospace; font-size: 8.8pt; color: #C8CED4;
}}

QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px 0; }}
QScrollBar::handle:vertical {{ background: {TRAIT_FORT}; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {ROUGE}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QMenu {{ background: {NUIT}; border: 1px solid {TRAIT_FORT}; padding: 4px; }}
QMenu::item {{ padding: 7px 20px; }}
QMenu::item:selected {{ background: {ROUGE}; color: white; }}
QMenu::separator {{ height: 1px; background: {TRAIT}; margin: 4px 6px; }}
"""
