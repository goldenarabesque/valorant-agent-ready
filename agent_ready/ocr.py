"""Lecture de texte 100 % locale (RapidOCR + ONNX Runtime).

Les modèles sont fournis dans le paquet `rapidocr` : rien n'est téléchargé
au lancement (et le garde réseau l'empêcherait de toute façon).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class BlocTexte:
    texte: str
    confiance: float
    cx: float        # centre, en fraction de la largeur de l'image
    cy: float        # centre, en fraction de la hauteur de l'image
    largeur: float   # fraction de la largeur
    hauteur: float   # fraction de la hauteur


class MoteurOCR:
    nom = "RapidOCR (local, ONNX)"

    def __init__(self, fils: int = 2) -> None:
        from rapidocr import RapidOCR  # import lourd : fait dans le thread de détection

        self._moteur = RapidOCR(
            params={
                "Global.use_cls": False,          # le texte du jeu est toujours horizontal
                "Global.text_score": 0.4,
                "Global.log_level": "critical",
                "Det.limit_type": "max",          # ne jamais agrandir l'image
                "Det.limit_side_len": 960,
                # Peu de cœurs : le jeu garde la priorité sur le processeur.
                "EngineConfig.onnxruntime.intra_op_num_threads": fils,
                "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            }
        )

    def lire(self, image_bgr: np.ndarray) -> list[BlocTexte]:
        h, w = image_bgr.shape[:2]
        resultat = self._moteur(image_bgr)
        boites = getattr(resultat, "boxes", None)
        textes = getattr(resultat, "txts", None) or ()
        scores = getattr(resultat, "scores", None) or ()
        if boites is None or len(textes) == 0:
            return []
        blocs: list[BlocTexte] = []
        for boite, texte, score in zip(boites, textes, scores):
            pts = np.asarray(boite, dtype=float).reshape(-1, 2)
            x0, y0 = pts.min(axis=0)
            x1, y1 = pts.max(axis=0)
            blocs.append(
                BlocTexte(
                    texte=str(texte),
                    confiance=float(score),
                    cx=float((x0 + x1) / 2 / w),
                    cy=float((y0 + y1) / 2 / h),
                    largeur=float((x1 - x0) / w),
                    hauteur=float((y1 - y0) / h),
                )
            )
        return blocs
