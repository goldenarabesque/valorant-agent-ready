"""Téléchargement des portraits : testé contre un faux serveur local (aucune image réelle)."""

from __future__ import annotations

import io
import json
import socket
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PIL import Image

from agent_ready import garde_reseau, portraits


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
        {"displayName": "Nouvelle", "displayIcon": f"{base}/img/b.png", "role": {"displayName": "Sentinel"}},
        {"displayName": "Piège", "displayIcon": f"{base}/img/faux.png", "role": {"displayName": "Duelist"}},
        {"displayName": "Ailleurs", "displayIcon": "https://exemple.invalid/x.png"},
    ]}
    (racine / "agents.json").write_text(json.dumps(donnees), encoding="utf-8")
    fil = threading.Thread(target=serveur.serve_forever, daemon=True)
    fil.start()
    yield base
    serveur.shutdown()


def test_telechargement_et_ajout_agents(faux_serveur, tmp_path):
    garde_reseau.activer()
    dossier = tmp_path / "portraits"
    perso = tmp_path / "agents_perso.json"
    vus = []
    resultat = portraits.telecharger(
        {"jett", "kayo"}, lambda i, n, nom: vus.append(nom),
        url_api=f"{faux_serveur}/agents.json", hotes=("127.0.0.1",), dossier=dossier, fichier_agents_perso=perso,
    )
    assert resultat.telecharges == 3
    assert sorted(f.name for f in dossier.glob("*.png")) == ["jett.png", "kayo.png", "nouvelle.png"]
    assert resultat.nouveaux_agents == ["Nouvelle"]
    assert len(resultat.erreurs) == 2  # faux PNG + hôte non autorisé
    assert json.loads(perso.read_text(encoding="utf-8"))["agents"][0] == {
        "nom": "Nouvelle", "role": "Sentinelle", "sigle": "NO",
    }
    assert len(vus) == 5


def test_reseau_refermé_apres_telechargement(faux_serveur, tmp_path):
    garde_reseau.activer()
    portraits.telecharger(set(), url_api=f"{faux_serveur}/agents.json", hotes=("127.0.0.1",),
                          dossier=tmp_path / "p", fichier_agents_perso=tmp_path / "a.json")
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
    assert not portraits.doit_telecharger(False, 0, "", jour)         # désactivé
    assert not portraits.doit_telecharger(True, 30, "2026-12-15", jour)
    assert portraits.doit_telecharger(True, 30, "2026-12-10", jour)   # une semaine plus tard
    assert portraits.doit_telecharger(True, 30, "n'importe quoi", jour)
