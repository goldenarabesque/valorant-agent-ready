"""Capture d'écran locale.

- La fenêtre VALORANT est repérée par son TITRE, avec l'API Windows standard
  (EnumWindows / GetClientRect). Le processus du jeu n'est jamais ouvert,
  aucune mémoire n'est lue, rien n'est injecté, Vanguard n'est pas sollicité.
- L'image est prise avec `mss` (copie des pixels affichés, comme une capture
  d'écran classique), réduite, puis gardée uniquement en mémoire vive.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

import cv2
import numpy as np

LARGEUR_ANALYSE = 960  # les images sont réduites à cette largeur avant analyse


@dataclass(frozen=True)
class FenetreJeu:
    x: int
    y: int
    largeur: int
    hauteur: int
    reduite: bool
    premier_plan: bool

    @property
    def centre(self) -> tuple[int, int]:
        return self.x + self.largeur // 2, self.y + self.hauteur // 2


# --------------------------------------------------------------------------
# Recherche de la fenêtre (Windows uniquement)
# --------------------------------------------------------------------------
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _ProcEnum = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user32.EnumWindows.argtypes = [_ProcEnum, wintypes.LPARAM]
    _user32.EnumWindows.restype = wintypes.BOOL
    _user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    _user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user32.IsWindowVisible.argtypes = [wintypes.HWND]
    _user32.IsIconic.argtypes = [wintypes.HWND]
    _user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    _user32.GetForegroundWindow.restype = wintypes.HWND

    def _fenetres_valorant() -> list[tuple[int, str]]:
        trouvees: list[tuple[int, str]] = []

        def rappel(hwnd, _lparam):
            try:
                if not _user32.IsWindowVisible(hwnd):
                    return True
                n = _user32.GetWindowTextLengthW(hwnd)
                if n == 0 or n > 64:
                    return True
                titre = ctypes.create_unicode_buffer(n + 1)
                _user32.GetWindowTextW(hwnd, titre, n + 1)
                if titre.value.strip().upper() != "VALORANT":
                    return True
                classe = ctypes.create_unicode_buffer(256)
                _user32.GetClassNameW(hwnd, classe, 256)
                trouvees.append((hwnd, classe.value))
            except Exception:  # noqa: BLE001 - un rappel ne doit jamais lever
                pass
            return True

        _user32.EnumWindows(_ProcEnum(rappel), 0)
        # La fenêtre du jeu (Unreal Engine) passe en premier si elle existe.
        trouvees.sort(key=lambda t: t[1] != "UnrealWindow")
        return trouvees

    def trouver_fenetre_valorant() -> FenetreJeu | None:
        """Position et état de la fenêtre VALORANT, ou None si elle est absente."""
        premier_plan = _user32.GetForegroundWindow()
        for hwnd, _classe in _fenetres_valorant():
            reduite = bool(_user32.IsIconic(hwnd))
            rect = wintypes.RECT()
            if not _user32.GetClientRect(hwnd, ctypes.byref(rect)):
                continue
            point = wintypes.POINT(0, 0)
            _user32.ClientToScreen(hwnd, ctypes.byref(point))
            largeur, hauteur = rect.right - rect.left, rect.bottom - rect.top
            if not reduite and (largeur < 320 or hauteur < 240):
                continue
            return FenetreJeu(point.x, point.y, largeur, hauteur, reduite, hwnd == premier_plan)
        return None

else:  # Linux / macOS : utile seulement pour le développement et les tests

    def trouver_fenetre_valorant() -> FenetreJeu | None:
        return None


# --------------------------------------------------------------------------
# Capture
# --------------------------------------------------------------------------
def reduire(image: np.ndarray, largeur: int = LARGEUR_ANALYSE) -> np.ndarray:
    h, w = image.shape[:2]
    if w <= largeur:
        return np.ascontiguousarray(image)
    nouvelle_h = max(1, round(h * largeur / w))
    return cv2.resize(image, (largeur, nouvelle_h), interpolation=cv2.INTER_AREA)


def est_noire(image: np.ndarray) -> bool:
    """Vrai si la capture est (quasi) noire : signe d'un plein écran exclusif non capturable."""
    petite = image[::8, ::8]
    return float(petite.mean()) < 4.0 and float(petite.std()) < 3.0


class Captureur:
    """Enveloppe de `mss`, à créer et utiliser dans un seul thread."""

    def __init__(self) -> None:
        self._sct = None

    def _mss(self):
        if self._sct is None:
            import mss  # import tardif : n'est chargé que si la détection sert

            fabrique = getattr(mss, "MSS", None) or mss.mss  # mss >= 10 : MSS ; avant : mss()
            self._sct = fabrique()
        return self._sct

    def ecrans(self) -> list[dict]:
        return [dict(m) for m in self._mss().monitors[1:]]

    def bureau(self) -> dict:
        return dict(self._mss().monitors[0])

    def capturer(self, zone: dict) -> np.ndarray:
        """Capture la zone (pixels physiques) et renvoie une image BGR réduite, en mémoire."""
        zone = _borner(zone, self.bureau())
        cliche = self._mss().grab(zone)
        bgra = np.asarray(cliche)
        image = reduire(bgra[:, :, :3])
        del cliche, bgra
        return image

    def fermer(self) -> None:
        if self._sct is not None:
            try:
                self._sct.close()
            except Exception:  # noqa: BLE001
                pass
            self._sct = None


def _borner(zone: dict, bureau: dict) -> dict:
    gauche = max(zone["left"], bureau["left"])
    haut = max(zone["top"], bureau["top"])
    droite = min(zone["left"] + zone["width"], bureau["left"] + bureau["width"])
    bas = min(zone["top"] + zone["height"], bureau["top"] + bureau["height"])
    return {"left": gauche, "top": haut, "width": max(1, droite - gauche), "height": max(1, bas - haut)}
