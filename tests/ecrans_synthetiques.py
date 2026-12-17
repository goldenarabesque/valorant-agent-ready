"""Écrans de test générés (aucune image du jeu) qui imitent la disposition des vrais écrans."""

from __future__ import annotations

import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

L, H = 1280, 720
_POLICES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
    "C:/Windows/Fonts/bahnschrift.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def police(taille: int) -> ImageFont.FreeTypeFont:
    for chemin in _POLICES:
        if Path(chemin).exists():
            return ImageFont.truetype(chemin, taille)
    return ImageFont.load_default(taille)


def _fond(graine: int, teinte=(20, 28, 40)) -> Image.Image:
    rnd = random.Random(graine)
    img = Image.new("RGB", (L, H), teinte)
    d = ImageDraw.Draw(img)
    for _ in range(14):
        x, y = rnd.randint(-200, L), rnd.randint(-200, H)
        r = rnd.randint(80, 380)
        c = tuple(min(255, max(0, t + rnd.randint(-15, 45))) for t in teinte)
        d.ellipse((x, y, x + r, y + r), fill=c)
    return img.filter(ImageFilter.GaussianBlur(28))


def _centre(d: ImageDraw.ImageDraw, texte: str, y: int, f, couleur=(236, 232, 225)):
    l = d.textlength(texte, font=f)
    d.text(((L - l) / 2, y), texte, font=f, fill=couleur)


def _bgr(img: Image.Image) -> np.ndarray:
    return np.ascontiguousarray(np.array(img)[:, :, ::-1])


def lobby(graine=1, texte_file="IN QUEUE") -> np.ndarray:
    img = _fond(graine)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, L, 64), fill=(14, 18, 26))
    for i, t in enumerate(["PLAY", "AGENTS", "COLLECTION", "CAREER", "BATTLEPASS"]):
        d.text((330 + i * 130, 22), t, font=police(18), fill=(200, 200, 200))
    _centre(d, texte_file, 80, police(24), (120, 230, 200))
    _centre(d, "0:42", 110, police(20))
    d.rectangle((520, 600, 760, 660), fill=(255, 70, 85))
    _centre(d, "CANCEL", 615, police(26), (255, 255, 255))
    return _bgr(img)


def match_trouve(graine=2, titre="MATCH FOUND") -> np.ndarray:
    img = _fond(graine, (16, 24, 34))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 250, L, 470), fill=(12, 16, 22))
    _centre(d, titre, 300, police(96))
    _centre(d, "ASCENT  //  COMPETITIVE", 420, police(22), (190, 190, 190))
    return _bgr(img)


_JOUEURS = ["Hasan", "Nyx", "kirito", "Mz", "Lune"]


def selection(graine=3, carte_teinte=(22, 30, 44), survol: str | None = None, bouton="LOCK IN",
              noms_equipe: list[str] | None = None) -> np.ndarray:
    rnd = random.Random(graine)
    img = _fond(graine, carte_teinte)
    d = ImageDraw.Draw(img)
    # Bandeau du haut : minuteur et emplacements d'équipe
    d.rectangle((0, 0, L, 92), fill=(12, 16, 24))
    _centre(d, str(rnd.randint(40, 80)), 18, police(40))
    for i in range(5):
        d.rectangle((140 + i * 70, 20, 190 + i * 70, 70), outline=(90, 110, 130), width=2)
        d.rectangle((900 + i * 70, 20, 950 + i * 70, 70), outline=(130, 80, 90), width=2)
    # Colonne gauche : joueurs de l'équipe
    noms_equipe = noms_equipe or []
    for i, joueur in enumerate(_JOUEURS):
        y = 130 + i * 78
        d.rectangle((20, y, 250, y + 64), fill=(18, 24, 34))
        d.text((90, y + 8), joueur, font=police(17), fill=(220, 220, 220))
        if i < len(noms_equipe):
            d.text((90, y + 34), noms_equipe[i].upper(), font=police(15), fill=(150, 200, 255))
    # Illustration centrale (varie beaucoup)
    if survol:
        for _ in range(6):
            x, y = rnd.randint(450, 760), rnd.randint(140, 380)
            d.ellipse((x, y, x + 160, y + 160), fill=tuple(rnd.randint(40, 200) for _ in range(3)))
        _centre(d, survol.upper(), 330, police(56))
    # Bouton de verrouillage
    d.rectangle((520, 470, 760, 520), fill=(70, 78, 86))
    if bouton:
        _centre(d, bouton, 480, police(26), (235, 235, 235))
    # Grille d'agents en bas
    for ligne in range(3):
        for col in range(10):
            x, y = 330 + col * 62, 545 + ligne * 58
            c = tuple(60 + (col * 37 + ligne * 53 + k * 29) % 140 for k in range(3))
            d.rectangle((x, y, x + 52, y + 50), fill=c, outline=(200, 200, 200))
    return _bgr(img)


def en_jeu(graine=4) -> np.ndarray:
    img = _fond(graine, (60, 70, 60))
    d = ImageDraw.Draw(img)
    d.rectangle((560, 640, 720, 700), fill=(10, 10, 10))
    d.text((580, 650), "100", font=police(36), fill=(255, 255, 255))
    d.text((1100, 650), "25 / 75", font=police(30), fill=(255, 255, 255))
    d.text((600, 10), "1  :  3", font=police(34), fill=(255, 255, 255))
    d.text((20, 600), "Nyx: lock in next round pls", font=police(16), fill=(255, 255, 255))
    return _bgr(img)


def bureau(graine=5) -> np.ndarray:
    img = Image.new("RGB", (L, H), (235, 238, 242))
    d = ImageDraw.Draw(img)
    d.rectangle((80, 60, 1200, 660), fill=(255, 255, 255), outline=(180, 180, 180))
    lignes = [
        "Rapport trimestriel - brouillon",
        "Block incoming requests before the deploy",
        "Please lock in your choices for the team dinner by Friday",
        "The match found earlier was a false positive in the search tool",
    ]
    for i, t in enumerate(lignes):
        d.text((300, 380 + i * 40), t, font=police(20), fill=(30, 30, 30))
    return _bgr(img)


def chargement(graine=6) -> np.ndarray:
    """Écran ambigu : beaucoup de noms d'agents mais ni bouton ni titre."""
    img = _fond(graine, (30, 30, 40))
    d = ImageDraw.Draw(img)
    for i, nom in enumerate(["JETT", "SOVA", "OMEN", "KILLJOY", "SKYE"]):
        x = 60 + i * 240
        d.rectangle((x, 160, x + 200, 520), fill=(40, 46, 60))
        d.text((x + 50, 540), nom, font=police(30), fill=(240, 240, 240))
    return _bgr(img)
