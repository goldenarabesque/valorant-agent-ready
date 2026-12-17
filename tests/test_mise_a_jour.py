"""Automatic updates: tested against a local fake server (no real download)."""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timedelta
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from agent_ready import mise_a_jour as maj
from agent_ready.config import Reglages

INSTALLEUR = b"MZ" + b"\x00fake installer\x00" * 5000


@pytest.fixture()
def faux_github(tmp_path):
    racine = tmp_path / "site"
    racine.mkdir()
    (racine / maj.NOM_INSTALLEUR).write_bytes(INSTALLEUR)
    somme = hashlib.sha256(INSTALLEUR).hexdigest()
    (racine / "bonnes.txt").write_text(f"{somme}  {maj.NOM_INSTALLEUR}\n{'0' * 64}  VALORANT-Agent-Ready-Portable.zip\n")
    (racine / "fausses.txt").write_text(f"{'a' * 64}  {maj.NOM_INSTALLEUR}\n")
    serveur = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(racine)))
    base = f"http://127.0.0.1:{serveur.server_address[1]}"
    (racine / "latest.json").write_text(json.dumps({
        "tag_name": "v9.1.0", "draft": False, "prerelease": False, "html_url": f"{base}/page",
        "assets": [
            {"name": maj.NOM_INSTALLEUR, "browser_download_url": f"{base}/{maj.NOM_INSTALLEUR}", "size": len(INSTALLEUR)},
            {"name": maj.NOM_SOMMES, "browser_download_url": f"{base}/bonnes.txt", "size": 100},
        ],
    }))
    fil = threading.Thread(target=serveur.serve_forever, daemon=True)
    fil.start()
    yield base
    serveur.shutdown()


def test_versions():
    assert maj.decouper("v1.5.0") == (1, 5)
    assert maj.plus_recente("v1.5.0", "1.4.0")
    assert maj.plus_recente("1.10.0", "1.9.9")
    assert maj.plus_recente("2.0.0-beta", "1.9")
    assert not maj.plus_recente("1.5", "1.5.0")
    assert not maj.plus_recente("1.4.9", "1.5.0")
    assert not maj.plus_recente("n'importe quoi", "1.0.0")


def test_quand_verifier():
    maintenant = datetime(2026, 12, 17, 22, 0)
    assert maj.doit_verifier(True, "", maintenant)
    assert not maj.doit_verifier(False, "", maintenant)
    assert not maj.doit_verifier(True, (maintenant - timedelta(hours=11)).isoformat(), maintenant)
    assert maj.doit_verifier(True, (maintenant - timedelta(hours=13)).isoformat(), maintenant)
    assert maj.doit_verifier(True, "hier", maintenant)


def _release(**autres):
    base = {"tag_name": "v1.6.0", "html_url": "https://github.com/x/y/releases/tag/v1.6.0", "assets": [
        {"name": maj.NOM_INSTALLEUR, "browser_download_url": "https://github.com/x/y/releases/download/v1.6.0/a.exe", "size": 10},
        {"name": maj.NOM_SOMMES, "browser_download_url": "https://github.com/x/y/releases/download/v1.6.0/s.txt"},
    ]}
    base.update(autres)
    return base


def test_lecture_de_la_release():
    v = maj.lire_release(_release(), "1.5.0")
    assert v is not None and v.version == "1.6.0" and v.taille == 10 and v.url_installeur.endswith("a.exe")
    assert maj.lire_release(_release(tag_name="v2"), "1.5.0").version == "2.0.0"
    assert maj.lire_release(_release(), "1.6.0") is None                 # up to date
    assert maj.lire_release(_release(draft=True), "1.0.0") is None
    assert maj.lire_release(_release(prerelease=True), "1.0.0") is None
    assert maj.lire_release(_release(assets=[]), "1.0.0") is None        # files not attached yet
    assert maj.lire_release([], "1.0.0") is None


def test_somme_attendue():
    s = "a" * 64
    assert maj.somme_attendue(f"{s}  {maj.NOM_INSTALLEUR}\n") == s
    assert maj.somme_attendue(f"{s.upper()} *{maj.NOM_INSTALLEUR}") == s
    with pytest.raises(maj.MiseAJourInvalide):
        maj.somme_attendue(f"{s}  autre.exe")
    with pytest.raises(maj.MiseAJourInvalide):
        maj.somme_attendue(f"pas-une-somme  {maj.NOM_INSTALLEUR}")


def test_cherche_puis_telecharge_et_verifie(faux_github, tmp_path):
    v = maj.chercher("1.5.0", url_api=f"{faux_github}/latest.json", hotes=("127.0.0.1",))
    assert v is not None and v.version == "9.1.0"
    assert maj.chercher("9.1.0", url_api=f"{faux_github}/latest.json", hotes=("127.0.0.1",)) is None
    dossier = tmp_path / "updates"
    dossier.mkdir()
    vus = []
    chemin = maj.telecharger(v, dossier, lambda r, t: vus.append((r, t)), hotes=("127.0.0.1",), verifier_hotes=False)
    assert chemin.name == "VALORANT-Agent-Ready-Setup-9.1.0.exe"
    assert chemin.read_bytes() == INSTALLEUR
    assert vus and vus[-1] == (len(INSTALLEUR), len(INSTALLEUR))
    assert not list(dossier.glob("*.part"))
    # already there and checked: not downloaded again
    assert maj.telecharger(v, dossier, hotes=("127.0.0.1",), verifier_hotes=False) == chemin


def test_mauvaise_somme_rien_n_est_garde(faux_github, tmp_path):
    v = maj.chercher("1.0.0", url_api=f"{faux_github}/latest.json", hotes=("127.0.0.1",))
    v = maj.Version(v.version, v.page, v.url_installeur, f"{faux_github}/fausses.txt", v.taille)
    dossier = tmp_path / "updates"
    dossier.mkdir()
    with pytest.raises(maj.MiseAJourInvalide):
        maj.telecharger(v, dossier, hotes=("127.0.0.1",), verifier_hotes=False)
    assert list(dossier.iterdir()) == []


def test_seul_github_est_accepte(tmp_path):
    v = maj.Version("9.0.0", "", "http://exemple.invalid/a.exe", "https://github.com/s.txt", 1)
    with pytest.raises(maj.MiseAJourInvalide):
        maj.telecharger(v, tmp_path)
    v = maj.Version("9.0.0", "", "https://github.com/a.exe", "https://evil.example/s.txt", 1)
    with pytest.raises(maj.MiseAJourInvalide):
        maj.telecharger(v, tmp_path)


def test_version_installee_ou_portable(tmp_path):
    assert not maj.est_installee(tmp_path)
    (tmp_path / maj.NOM_UNINSTALLER).write_bytes(b"")
    assert maj.est_installee(tmp_path)
    assert not maj.est_installee(None)  # running from source: never "installed"


def test_nettoyage(tmp_path):
    for nom in ("VALORANT-Agent-Ready-Setup-1.4.0.exe", "VALORANT-Agent-Ready-Setup-1.5.0.exe",
                "VALORANT-Agent-Ready-Setup-1.6.0.exe", "VALORANT-Agent-Ready-Setup-1.6.0.exe.part", "notes.txt"):
        (tmp_path / nom).write_bytes(b"x")
    maj.nettoyer(tmp_path, "1.5.0")
    assert sorted(f.name for f in tmp_path.iterdir()) == ["VALORANT-Agent-Ready-Setup-1.6.0.exe", "notes.txt"]


def test_commande_d_installation():
    cmd = maj.commande_installation(Path(r"C:\Users\O'Neil\AppData\Roaming\x\Setup.exe"), 4242, Path(r"C:\t\log.txt"))
    assert cmd[0] == "powershell.exe" and "-WindowStyle" in cmd
    script = cmd[-1]
    assert "Wait-Process -Id 4242" in script
    assert "O''Neil" in script                         # quote escaped for PowerShell
    for option in ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/apresmaj=1", "/LOG="):
        assert option in script


def test_reglages_maj(tmp_path):
    chemin = tmp_path / "reglages.json"
    chemin.write_text(json.dumps({"maj_auto": False, "maj_derniere": "pas une date", "maj_verifier": "oui"}))
    r = Reglages.charger(chemin)
    assert r.maj_auto is False and r.maj_derniere == "" and r.maj_verifier is True
