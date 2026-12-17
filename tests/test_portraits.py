"""Check for new agents: tested against a local fake server (no real images)."""

from __future__ import annotations

import io
import json
import socket
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PIL import Image

from agent_ready import garde_reseau, portraits, profils


def _png(couleur) -> bytes:
    tampon = io.BytesIO()
    Image.new("RGBA", (64, 64), couleur).save(tampon, "PNG")
    return tampon.getvalue()


@pytest.fixture()
def faux_serveur(tmp_path):
    racine = tmp_path / "site"
    (racine / "img").mkdir(parents=True)
    (racine / "img" / "a.png").write_bytes(_png((255, 0, 0, 255)))
    (racine / "img" / "b.png").write_bytes(_png((0, 255, 0, 255)))
    (racine / "img" / "faux.png").write_bytes(b"<html>pas une image</html>")
    serveur = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(racine)))
    port = serveur.server_address[1]
    base = f"http://127.0.0.1:{port}"
    donnees = {"status": 200, "data": [
        {"displayName": "Jett", "displayIcon": f"{base}/img/a.png", "role": {"displayName": "Duelist"}},
        {"displayName": "KAY/O", "displayIcon": f"{base}/img/b.png", "role": {"displayName": "Initiator"}},
        {"displayName": "Nouvelle", "uuid": "1234", "displayIcon": f"{base}/img/b.png",
         "fullPortrait": f"{base}/img/a.png", "background": f"{base}/img/faux.png",
         "description": "A <whitebold>new</> agent.\r\n\r\nSecond line.",
         "backgroundGradientColors": ["25607aff", "0f1923ff", "0f1923ff", "25607aff"],
         "role": {"displayName": "Sentinel"},
         "abilities": [
             {"slot": "Ultimate", "displayName": "Big One", "description": "FIRE to <debuffred>win</>.",
              "displayIcon": f"{base}/img/a.png"},
             {"slot": "Grenade", "displayName": "Small One", "description": "EQUIP it.",
              "displayIcon": f"{base}/img/b.png"},
             {"slot": "Passive", "displayName": "Calm", "description": "Always on.", "displayIcon": None},
             {"slot": "Bizarre", "displayName": "Ignored"},
         ]},
        {"displayName": "Piège", "displayIcon": f"{base}/img/faux.png", "role": {"displayName": "Duelist"}},
        {"displayName": "Ailleurs", "displayIcon": "https://exemple.invalid/x.png"},
    ]}
    (racine / "agents.json").write_text(json.dumps(donnees), encoding="utf-8")
    fil = threading.Thread(target=serveur.serve_forever, daemon=True)
    fil.start()
    yield base
    serveur.shutdown()


def test_seuls_les_nouveaux_agents_sont_telecharges(faux_serveur, tmp_path):
    garde_reseau.activer()
    dossier = tmp_path / "agents"
    perso = tmp_path / "agents_perso.json"
    fichier_profils = tmp_path / "profils.json"
    vus = []
    resultat = portraits.telecharger(
        {"jett", "kayo"}, lambda i, n, nom: vus.append(nom),
        url_api=f"{faux_serveur}/agents.json", hotes=("127.0.0.1",), dossier=dossier,
        fichier_agents_perso=perso, fichier_profils=fichier_profils, embarques={"jett", "kayo"},
    )
    assert resultat.verifies == 5 and len(vus) == 5
    assert resultat.telecharges == 1
    assert resultat.nouveaux_agents == ["Nouvelle"]
    # bundled agents are skipped; the new one gets its icon, portrait and ability icons
    assert sorted(p.relative_to(dossier).as_posix() for p in dossier.rglob("*.png")) == [
        "nouvelle/abilities/grenade.png", "nouvelle/abilities/ultimate.png",
        "nouvelle/icon.png", "nouvelle/portrait.png",
    ]
    # errors: fake background PNG, fake icon PNG, host not allowed
    assert len(resultat.erreurs) == 3
    assert json.loads(perso.read_text(encoding="utf-8"))["agents"][0] == {
        "nom": "Nouvelle", "role": "Sentinel", "sigle": "NO", "couleur": "#54B5E0",
    }
    profil = json.loads(fichier_profils.read_text(encoding="utf-8"))["agents"][0]
    assert profil["description"] == "A new agent.\n\nSecond line."
    assert profil["couleurs"][:2] == ["#25607A", "#0F1923"]
    assert [(c["touche"], c["nom"], c["icone"]) for c in profil["competences"]] == [
        ("X", "Big One", "abilities/ultimate.png"), ("C", "Small One", "abilities/grenade.png"), ("Passive", "Calm", None),
    ]
    assert profil["competences"][0]["description"] == "FIRE to win."


def test_profil_telecharge_lisible(faux_serveur, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    profils.vider_cache()
    garde_reseau.activer()
    portraits.telecharger({"jett", "kayo"}, url_api=f"{faux_serveur}/agents.json", hotes=("127.0.0.1",),
                          embarques={"jett", "kayo"})
    p = profils.profil("Nouvelle")
    assert p is not None and p.role == "Sentinel"
    assert [c.touche for c in p.competences] == ["C", "X", "Passive"]  # game order
    assert p.competences[0].icone is not None and p.competences[2].icone is None
    assert profils.chemin_image("nouvelle", "portrait") is not None
    assert profils.chemin_image("nouvelle", "background") is None  # the fake PNG was refused
    profils.vider_cache()


def test_network_closed_after_download(faux_serveur, tmp_path):
    garde_reseau.activer()
    portraits.telecharger(set(), url_api=f"{faux_serveur}/agents.json", hotes=("127.0.0.1",),
                          dossier=tmp_path / "p", fichier_agents_perso=tmp_path / "a.json",
                          fichier_profils=tmp_path / "pr.json", embarques=set())
    with pytest.raises(garde_reseau.ReseauBloque):
        socket.create_connection(("127.0.0.1", int(faux_serveur.rsplit(":", 1)[1])), timeout=1)


def test_seuls_les_hotes_nommes_sont_ouverts():
    garde_reseau.activer()
    with garde_reseau.autoriser("valorant-api.com"):
        with pytest.raises(garde_reseau.ReseauBloque):
            socket.getaddrinfo("example.com", 443)
        s = socket.socket()
        try:
            with pytest.raises(garde_reseau.ReseauBloque):
                s.connect(("93.184.215.14", 443))
        finally:
            s.close()


def test_quand_telecharger():
    from datetime import date

    jour = date(2026, 12, 17)
    assert portraits.doit_telecharger(True, 0, "", jour)              # premier lancement
    assert not portraits.doit_telecharger(False, 0, "", jour)         # turned off
    assert not portraits.doit_telecharger(True, 30, "2026-12-15", jour)
    assert portraits.doit_telecharger(True, 30, "2026-12-10", jour)   # une semaine plus tard
    assert portraits.doit_telecharger(True, 30, "n'importe quoi", jour)
