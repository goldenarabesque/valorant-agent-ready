"""Fully local text recognition (RapidOCR + ONNX Runtime).

The models ship inside the `rapidocr` package: nothing is downloaded at launch
(and the network guard would prevent it anyway).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class BlocTexte:
    texte: str
    confiance: float
    cx: float        # center, as a fraction of the image width
    cy: float        # center, as a fraction of the image height
    largeur: float   # fraction of the width
    hauteur: float   # fraction of the height


class MoteurOCR:
    nom = "RapidOCR (local, ONNX)"

    def __init__(self, fils: int = 2) -> None:
        from rapidocr import RapidOCR  # heavy import: done in the detection thread

        self._moteur = RapidOCR(
            params={
                "Global.use_cls": False,          # in-game text is always horizontal
                "Global.text_score": 0.4,
                "Global.log_level": "critical",
                "Det.limit_type": "max",          # never upscale the image
                "Det.limit_side_len": 960,
                # Few cores: the game keeps priority on the CPU.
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
