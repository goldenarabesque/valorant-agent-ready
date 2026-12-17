""""Protocole 2027" art direction: a modern, luminous take on a tactical interface.

- Deep night background with soft red / cyan / violet aurora glows.
- Frosted-glass panels: translucent fills, hairline borders, a light top edge.
- Signal red to pink gradients for anything active, green for confirmed,
  amber for uncertain, steel blue for waiting.
- Generous radii, glow instead of hard shadows, smooth motion.
- Segoe UI Variable Display for headings, Segoe UI Variable Text for body text.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainterPath

# ---------------------------------------------------------------- palette
ENCRE = "#06080F"          # window background (deepest)
NUIT = "#0D1220"           # solid panel fallback
NUIT_2 = "#161D2E"         # hover, raised elements
CHAMP = "#0A0F1A"          # input fields
TRAIT = "#222B3D"          # hairlines
TRAIT_FORT = "#34405A"
CREME = "#F2F4F8"          # main text
GRIS = "#98A2B5"           # secondary text
GRIS_FAIBLE = "#5B6579"
ROUGE = "#FF4655"          # signal red
ROSE = "#FF2E7E"           # gradient partner of the red
ROUGE_SOMBRE = "#C2304A"
VERT = "#2CE5B0"           # confirmed
AMBRE = "#FFB84D"          # match found / uncertain
ACIER = "#6FB8FF"          # waiting
CYAN = "#38D9FF"
VIOLET = "#8B6BFF"

# Aliases used in the rest of the code
FOND, SURFACE, SURFACE_2 = ENCRE, NUIT, NUIT_2
BORDURE, BORDURE_FORTE = TRAIT, TRAIT_FORT
TEXTE, TEXTE_DOUX, TEXTE_FAIBLE = CREME, GRIS, GRIS_FAIBLE
ACCENT, SUCCES, ALERTE, INFO = ROUGE, VERT, AMBRE, ACIER

RAYON = 20.0               # panel radius
RAYON_PETIT = 12.0         # buttons, fields

POLICE_TITRE = ["Segoe UI Variable Display", "Segoe UI Variable", "Segoe UI", "Inter", "DejaVu Sans"]
POLICE_TEXTE = ["Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", "Inter", "DejaVu Sans"]
POLICE_CHIFFRES = ["Cascadia Mono", "Consolas", "DejaVu Sans Mono"]


def police(taille: float, gras: int = QFont.Weight.Normal, titre: bool = False,
           espacement: float = 0.0, chiffres: bool = False) -> QFont:
    f = QFont()
    f.setFamilies(POLICE_CHIFFRES if chiffres else (POLICE_TITRE if titre else POLICE_TEXTE))
    f.setPointSizeF(taille)
    f.setWeight(QFont.Weight(gras))
    if espacement:
        f.setLetterSpacing(QFont.AbsoluteSpacing, espacement)
    return f


def couleur(hexa: str | QColor, alpha: int = 255) -> QColor:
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


def arrondi(r: QRectF, rayon: float) -> QPainterPath:
    p = QPainterPath()
    p.addRoundedRect(r, rayon, rayon)
    return p


def chanfrein(r: QRectF, c: float, coins: str = "hd bg") -> QPainterPath:
    """Rounded rectangle (kept under its old name: shapes are now rounded, not cut)."""
    return arrondi(r, c)


def degrade_accent(r: QRectF, a: str = ROUGE, b: str = ROSE) -> QLinearGradient:
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0.0, QColor(a))
    g.setColorAt(1.0, QColor(b))
    return g


FEUILLE = f"""
* {{ outline: 0; }}
QWidget {{ color: {CREME}; }}
QMainWindow, QDialog {{ background: {ENCRE}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QToolTip {{ background: {NUIT_2}; color: {CREME}; border: 1px solid {TRAIT_FORT}; padding: 7px 9px; border-radius: 8px; }}

#libelle {{ color: {CREME}; }}
#aide {{ color: {GRIS}; font-size: 8.8pt; }}
#faible {{ color: {GRIS_FAIBLE}; font-size: 8.3pt; }}
QFrame#bandeauMaj {{ background: rgba(44,229,176,0.07); border: 1px solid rgba(44,229,176,0.32); border-radius: 12px; }}
QFrame#bandeauMaj QLabel {{ background: transparent; border: none; }}
#separateur {{ background: rgba(255,255,255,0.06); max-height: 1px; min-height: 1px; border: none; }}

QLineEdit {{
    background: rgba(255,255,255,0.045); border: 1px solid rgba(255,255,255,0.09);
    border-radius: {RAYON_PETIT:.0f}px; padding: 10px 14px; selection-background-color: {ROUGE};
    font-size: 10pt;
}}
QLineEdit:hover {{ border-color: rgba(255,255,255,0.16); }}
QLineEdit:focus {{ border: 1px solid {ROUGE}; background: rgba(255,70,85,0.06); }}

QPushButton {{
    background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10); border-radius: {RAYON_PETIT:.0f}px;
    padding: 8px 14px; color: {CREME};
}}
QPushButton:hover {{ background: rgba(255,255,255,0.10); }}
QPushButton:disabled {{ color: {GRIS_FAIBLE}; }}
QPushButton#onglet {{
    background: transparent; border: 1px solid transparent; border-radius: 10px;
    padding: 6px 12px; margin-right: 4px; color: {GRIS}; font-size: 9pt; font-weight: 600;
}}
QPushButton#onglet:hover {{ color: {CREME}; background: rgba(255,255,255,0.05); }}
QPushButton#onglet:checked {{ color: white; background: rgba(255,70,85,0.18); border: 1px solid rgba(255,70,85,0.55); }}
QPushButton#lien {{
    background: transparent; border: none; color: {GRIS}; padding: 4px 2px; font-size: 9pt; font-weight: 600;
}}
QPushButton#lien:hover {{ color: {CREME}; }}

QListWidget {{ background: transparent; border: none; }}

QComboBox {{
    background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.10); border-radius: 10px;
    padding: 6px 12px; min-width: 112px; color: {CREME};
}}
QComboBox:hover {{ border-color: rgba(255,255,255,0.20); }}
QComboBox:disabled {{ color: {GRIS_FAIBLE}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background: {NUIT_2}; border: 1px solid {TRAIT_FORT}; border-radius: 10px; padding: 4px;
    selection-background-color: rgba(255,70,85,0.35); selection-color: white;
}}

QSpinBox {{
    background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.10); border-radius: 10px;
    padding: 5px 9px; color: {CREME};
}}
QSpinBox::up-button, QSpinBox::down-button {{ width: 16px; border: none; background: transparent; }}

QRadioButton {{ spacing: 10px; color: {CREME}; }}
QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 8px; border: 2px solid {TRAIT_FORT}; background: transparent; }}
QRadioButton::indicator:hover {{ border-color: {GRIS}; }}
QRadioButton::indicator:checked {{ border: 5px solid {ROUGE}; background: white; width: 8px; height: 8px; }}

QPlainTextEdit {{
    background: rgba(0,0,0,0.25); border: 1px solid rgba(255,255,255,0.08); border-radius: {RAYON_PETIT:.0f}px;
    padding: 8px; font-family: "Cascadia Mono", Consolas, "DejaVu Sans Mono", monospace; font-size: 8.8pt;
    color: #C9D2E0;
}}

QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 1px; }}
QScrollBar::handle:vertical {{ background: rgba(255,255,255,0.14); border-radius: 3px; min-height: 36px; }}
QScrollBar::handle:vertical:hover {{ background: rgba(255,70,85,0.7); }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QMenu {{ background: {NUIT_2}; border: 1px solid {TRAIT_FORT}; padding: 6px; border-radius: 12px; }}
QMenu::item {{ padding: 8px 22px; border-radius: 8px; }}
QMenu::item:selected {{ background: rgba(255,70,85,0.30); }}
QMenu::separator {{ height: 1px; background: {TRAIT}; margin: 5px 8px; }}
"""
