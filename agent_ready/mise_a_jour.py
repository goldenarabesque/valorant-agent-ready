"""Automatic updates, from the project's GitHub releases.

At launch, then every 12 hours, the app asks GitHub for the latest published release
(api.github.com). When it is newer than this version:

- installed version (made by the installer): the installer is downloaded in the background
  into the settings folder, then checked against the SHA-256 published with the release
  (SHA256SUMS.txt, made by the same GitHub Actions build). If the sum doesn't match, the file
  is deleted and nothing is installed. The update is then installed silently, only while
  VALORANT isn't running, and the app restarts by itself;
- portable version (zip): the app can't replace itself, so it only says a new version is out
  and opens the download page.

Only GitHub hosts are allowed during these requests (see garde_reseau). Nothing about you is
sent: no capture, no ID, no setting, just a standard request for the public release list.
The check can be turned off in Advanced tools; automatic install can be turned off separately.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from . import __version__, garde_reseau
from .config import dossier_config

DEPOT = "goldenarabesque/valorant-agent-ready"
URL_API = f"https://api.github.com/repos/{DEPOT}/releases/latest"
URL_PAGE = f"https://github.com/{DEPOT}/releases/latest"
HOTES_API = ("api.github.com",)
# release files: github.com answers with a redirect to GitHub's file servers
HOTES_FICHIERS = (
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
)
NOM_INSTALLEUR = "VALORANT-Agent-Ready-Setup.exe"
NOM_SOMMES = "SHA256SUMS.txt"
INTERVALLE = timedelta(hours=12)
TAILLE_MAX_JSON = 1024 * 1024
TAILLE_MAX_SOMMES = 64 * 1024
TAILLE_MAX_INSTALLEUR = 600 * 1024 * 1024
BLOC = 256 * 1024
NOM_UNINSTALLER = "unins000.exe"  # left by Inno Setup next to the installed app


class MiseAJourInvalide(ValueError):
    """The release or the downloaded file doesn't look right: nothing is installed."""


@dataclass(frozen=True)
class Version:
    version: str            # "1.5.0"
    page: str               # release page on GitHub
    url_installeur: str
    url_sommes: str
    taille: int


# -------------------------------------------------------------------- versions
def decouper(version: str) -> tuple[int, ...]:
    """"v1.5.0" -> (1, 5, 0). Anything after the numbers (-beta…) is ignored."""
    m = re.match(r"\s*v?(\d+(?:\.\d+)*)", str(version or ""))
    if not m:
        return ()
    parties = [int(p) for p in m.group(1).split(".")]
    while len(parties) > 1 and parties[-1] == 0:
        parties.pop()
    return tuple(parties)


def plus_recente(candidate: str, actuelle: str = __version__) -> bool:
    a, b = decouper(candidate), decouper(actuelle)
    return bool(a) and a > b


def doit_verifier(auto: bool, derniere: str, maintenant: datetime | None = None) -> bool:
    """Never checked, or last check at least 12 hours ago."""
    if not auto:
        return False
    try:
        quand = datetime.fromisoformat(derniere)
    except ValueError:
        return True
    return (maintenant or datetime.now()) - quand >= INTERVALLE


# -------------------------------------------------------------------- install type
def dossier_app() -> Path | None:
    """Folder of the running executable (None when running from source)."""
    if not getattr(sys, "frozen", False):
        return None
    return Path(sys.executable).resolve().parent


def est_installee(dossier: Path | None = None) -> bool:
    """True for the version set up by the installer (it can update itself), False for the zip or the source."""
    dossier = dossier if dossier is not None else dossier_app()
    return dossier is not None and (dossier / NOM_UNINSTALLER).is_file()


def dossier_telechargements() -> Path:
    dossier = dossier_config() / "updates"
    dossier.mkdir(parents=True, exist_ok=True)
    return dossier


def nettoyer(dossier: Path | None = None, actuelle: str = __version__) -> None:
    """Deletes installers already installed (same or older version) and unfinished downloads."""
    dossier = dossier or dossier_telechargements()
    for f in dossier.glob("VALORANT-Agent-Ready-Setup-*"):
        v = f.name.removeprefix("VALORANT-Agent-Ready-Setup-").removesuffix(".part").removesuffix(".exe")
        if f.suffix == ".part" or not plus_recente(v, actuelle):
            try:
                f.unlink()
            except OSError:
                pass


# -------------------------------------------------------------------- network
def _ouvrir(url: str, accept: str = "*/*"):
    requete = urllib.request.Request(url, headers={
        "User-Agent": "VALORANT-Agent-Ready",
        "Accept": accept,
    })
    return urllib.request.urlopen(requete, timeout=30)  # noqa: S310 - hosts filtered by the guard


def _lire(url: str, limite: int, accept: str = "*/*") -> bytes:
    with _ouvrir(url, accept) as reponse:
        donnees = reponse.read(limite + 1)
    if len(donnees) > limite:
        raise MiseAJourInvalide("response too large")
    return donnees


def _verifier_hote(url: str) -> None:
    hote = (urlparse(url).hostname or "").lower()
    if urlparse(url).scheme != "https" or hote not in HOTES_FICHIERS:
        raise MiseAJourInvalide(f"unexpected download address: {hote or url}")


def lire_release(donnees: dict, actuelle: str = __version__) -> Version | None:
    """Reads the GitHub answer; returns the new version, or None if this one is up to date."""
    if not isinstance(donnees, dict) or donnees.get("draft") or donnees.get("prerelease"):
        return None
    tag = str(donnees.get("tag_name") or "")
    if not plus_recente(tag, actuelle):
        return None
    fichiers = {str(a.get("name")): a for a in donnees.get("assets") or [] if isinstance(a, dict)}
    installeur, sommes = fichiers.get(NOM_INSTALLEUR), fichiers.get(NOM_SOMMES)
    if not installeur or not sommes:
        return None  # release still being built: its files are attached a few minutes after publishing
    version = ".".join(str(n) for n in decouper(tag)) if decouper(tag) else tag
    while version.count(".") < 2:
        version += ".0"
    return Version(
        version=version,
        page=str(donnees.get("html_url") or URL_PAGE),
        url_installeur=str(installeur.get("browser_download_url") or ""),
        url_sommes=str(sommes.get("browser_download_url") or ""),
        taille=int(installeur.get("size") or 0),
    )


def chercher(actuelle: str = __version__, url_api: str = URL_API, hotes: tuple[str, ...] = HOTES_API) -> Version | None:
    """Asks GitHub for the latest release. Raises OSError/ValueError when GitHub can't be reached."""
    with garde_reseau.autoriser(*hotes):
        brut = _lire(url_api, TAILLE_MAX_JSON, accept="application/vnd.github+json")
    return lire_release(json.loads(brut.decode("utf-8")), actuelle)


def somme_attendue(texte: str, nom: str = NOM_INSTALLEUR) -> str:
    """Finds the installer's SHA-256 in SHA256SUMS.txt ("<64 hex>  <file name>" lines)."""
    for ligne in texte.splitlines():
        parties = ligne.strip().split()
        if len(parties) >= 2 and parties[-1].lstrip("*") == nom:
            somme = parties[0].lower()
            if re.fullmatch(r"[0-9a-f]{64}", somme):
                return somme
    raise MiseAJourInvalide(f"{nom} is missing from {NOM_SOMMES}")


def telecharger(
    v: Version,
    dossier: Path | None = None,
    progression: Callable[[int, int], None] | None = None,
    hotes: tuple[str, ...] = HOTES_FICHIERS,
    verifier_hotes: bool = True,
) -> Path:
    """Downloads the installer, checks its SHA-256, and returns its path. Deletes it on any doubt."""
    dossier = dossier or dossier_telechargements()
    final = dossier / f"VALORANT-Agent-Ready-Setup-{v.version}.exe"
    partiel = final.with_name(final.name + ".part")
    if verifier_hotes:
        _verifier_hote(v.url_installeur)
        _verifier_hote(v.url_sommes)
    with garde_reseau.autoriser(*hotes):
        attendue = somme_attendue(_lire(v.url_sommes, TAILLE_MAX_SOMMES).decode("utf-8", "replace"))
        if final.is_file() and _sha256(final) == attendue:
            return final  # already downloaded and checked
        empreinte, recu = hashlib.sha256(), 0
        try:
            with _ouvrir(v.url_installeur) as reponse, open(partiel, "wb") as sortie:
                total = int(reponse.headers.get("Content-Length") or v.taille or 0)
                if total > TAILLE_MAX_INSTALLEUR:
                    raise MiseAJourInvalide("installer too large")
                while True:
                    bloc = reponse.read(BLOC)
                    if not bloc:
                        break
                    recu += len(bloc)
                    if recu > TAILLE_MAX_INSTALLEUR:
                        raise MiseAJourInvalide("installer too large")
                    empreinte.update(bloc)
                    sortie.write(bloc)
                    if progression:
                        progression(recu, total)
            if empreinte.hexdigest() != attendue:
                raise MiseAJourInvalide("the installer doesn't match the SHA-256 published with the release")
            os.replace(partiel, final)
        except BaseException:
            try:
                partiel.unlink()
            except OSError:
                pass
            raise
    return final


def _sha256(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(BLOC), b""):
            h.update(bloc)
    return h.hexdigest()


# -------------------------------------------------------------------- install
def commande_installation(installeur: Path, pid: int, journal: Path) -> list[str]:
    """Waits for this app to close, then runs the installer silently; the installer restarts the app."""
    script = (
        f"Wait-Process -Id {int(pid)} -Timeout 60 -ErrorAction SilentlyContinue; "
        "Start-Sleep -Milliseconds 500; "
        f"Start-Process -FilePath '{_ps(installeur)}' -ArgumentList "
        f"'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-','/apresmaj=1','/LOG=\"{_ps(journal)}\"'"
    )
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-WindowStyle", "Hidden", "-Command", script]


def _ps(chemin: Path) -> str:
    """Path inside a single-quoted PowerShell string."""
    return str(chemin).replace("'", "''")


def lancer_installation(installeur: Path) -> None:
    """Starts the install in the background (it begins once the app has quit)."""
    if sys.platform != "win32":
        raise OSError("automatic install is only available on Windows")
    journal = dossier_telechargements() / "update-log.txt"
    drapeaux = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED_PROCESS | NEW_PROCESS_GROUP | NO_WINDOW
    subprocess.Popen(  # noqa: S603 - fixed command, checked installer
        commande_installation(installeur, os.getpid(), journal),
        creationflags=drapeaux, close_fds=True,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
