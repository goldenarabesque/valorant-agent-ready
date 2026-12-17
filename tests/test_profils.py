"""Bundled agent profiles and images."""

from __future__ import annotations

import json

import pytest
from PIL import Image

from agent_ready import portraits, profils
from agent_ready.agents import DOSSIER_DONNEES, ROLES, cle_agent


@pytest.fixture()
def embarques():
    return profils._lire(profils.FICHIER_PROFILS, profils.DOSSIER_IMAGES)


def test_un_profil_par_agent_de_la_liste(embarques):
    liste = json.loads((DOSSIER_DONNEES / "agents.json").read_text(encoding="utf-8"))["agents"]
    assert {cle_agent(a["nom"]) for a in liste} == set(embarques)
    assert len(embarques) == 30
    for a in liste:
        assert embarques[cle_agent(a["nom"])].role == a["role"]


def test_profils_complets(embarques):
    for cle, p in embarques.items():
        assert p.role in ROLES and p.description and len(p.couleurs) == 4
        touches = [c.touche for c in p.competences]
        assert touches[:4] == ["C", "Q", "E", "X"], cle
        assert touches[4:] in ([], ["Passive"]), cle
        for c in p.competences:
            assert c.nom and c.description and "<" not in c.description
            if c.touche != "Passive":
                assert c.icone is not None and c.icone.is_file(), (cle, c.nom)


def test_images_embarquees(embarques):
    for cle in embarques:
        for type_, (largeur_max, hauteur_max) in {"icon": (256, 256), "portrait": (1024, 900),
                                                   "background": (350, 512)}.items():
            chemin = profils.DOSSIER_IMAGES / cle / f"{type_}.png"
            with Image.open(chemin) as im:
                assert im.format == "PNG" and im.mode == "RGBA", chemin
                assert im.width <= largeur_max and im.height <= hauteur_max, chemin
    for role in ROLES:
        assert profils.chemin_role(role) is not None


def test_ordre_de_recherche_des_images(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert profils.chemin_image("jett", "portrait") == profils.DOSSIER_IMAGES / "jett" / "portrait.png"
    assert profils.chemin_image("inconnu", "icon") is None
    nouveau = profils.dossier_agents_telecharges() / "inconnu" / "icon.png"
    nouveau.parent.mkdir(parents=True)
    nouveau.write_bytes(b"x")
    assert profils.chemin_image("inconnu", "icon") == nouveau
    with pytest.raises(ValueError):
        profils.chemin_image("jett", "killfeed")


def test_portraits_installes_compte_les_agents_embarques(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert portraits.portraits_installes() == 30


def test_texte_et_couleurs():
    assert profils.texte_brut("EQUIP <whitebold>Wingman</>.\r\n\r\nDone.\u00a0") == "EQUIP Wingman.\n\nDone."
    assert profils.couleur_vive("#25607A") == "#54B5E0"
    assert profils.couleurs_propres(["25607aff", "pas une couleur", "#0F1923"]) == ("#25607A", "#0F1923")
    assert profils.couleurs_propres(None) == profils.COULEURS_DEFAUT
