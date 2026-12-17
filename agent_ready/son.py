"""Small, subtle chime generated locally (no sound file downloaded)."""

from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

from .config import dossier_config


def _chemin_wav() -> Path:
    chemin = dossier_config() / "alerte.wav"
    if not chemin.exists():
        frequence = 44100
        morceaux = []
        for note, duree in ((880.0, 0.13), (1318.5, 0.22)):
            t = np.linspace(0, duree, int(frequence * duree), endpoint=False)
            enveloppe = np.minimum(1.0, t / 0.01) * np.exp(-t * 9)
            morceaux.append(0.28 * enveloppe * np.sin(2 * np.pi * note * t))
        signal = (np.concatenate(morceaux) * 32767).astype(np.int16)
        with wave.open(str(chemin), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(frequence)
            f.writeframes(signal.tobytes())
    return chemin


def jouer_alerte() -> None:
    try:
        if sys.platform == "win32":
            import winsound

            winsound.PlaySound(
                str(_chemin_wav()), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
            )
        else:
            from PySide6.QtWidgets import QApplication

            QApplication.beep()
    except Exception:  # noqa: BLE001 - a failed sound must never get in the way
        pass
