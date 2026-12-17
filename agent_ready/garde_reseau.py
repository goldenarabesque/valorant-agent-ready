"""Garde réseau : bloque toute connexion sortante faite depuis le code Python.

L'application n'a besoin d'aucun accès réseau pour détecter l'écran. Ce garde
est activé au tout début du lancement : si une bibliothèque tentait quand même
de se connecter (téléchargement, télémétrie…), la tentative échouerait.
Aucune image ne peut donc quitter le PC par ce biais.

Seule exception, déclenchée par toi : `autoriser(...)` ouvre, le temps d'un
téléchargement, l'accès à quelques hôtes nommés (portraits publics des agents).
Tout autre hôte reste bloqué, et l'accès se referme juste après.
"""

from __future__ import annotations

import socket
import threading
from contextlib import contextmanager


class ReseauBloque(OSError):
    """Levée lorsqu'un code tente d'utiliser le réseau."""


_actif = False
_MESSAGE = (
    "VALORANT Agent Ready fonctionne hors ligne : "
    "aucune connexion réseau n'est autorisée."
)
_originaux: dict = {}
_verrou = threading.Lock()
_hotes_autorises: set[str] = set()
_ips_autorisees: set[str] = set()


def _nom(hote) -> str:
    if isinstance(hote, bytes):
        hote = hote.decode("ascii", "ignore")
    return str(hote or "").strip().lower().rstrip(".")


def _getaddrinfo(hote, *args, **kwargs):
    with _verrou:
        permis = _nom(hote) in _hotes_autorises
    if not permis:
        raise ReseauBloque(_MESSAGE)
    resultats = _originaux["getaddrinfo"](hote, *args, **kwargs)
    with _verrou:
        _ips_autorisees.update(str(r[4][0]) for r in resultats)
    return resultats


def _adresse_permise(adresse) -> bool:
    ip = adresse[0] if isinstance(adresse, tuple) and adresse else None
    with _verrou:
        return ip is not None and str(ip) in _ips_autorisees


def _connect(self, adresse):
    if not _adresse_permise(adresse):
        raise ReseauBloque(_MESSAGE)
    return _originaux["connect"](self, adresse)


def _connect_ex(self, adresse):
    if not _adresse_permise(adresse):
        raise ReseauBloque(_MESSAGE)
    return _originaux["connect_ex"](self, adresse)


def _create_connection(adresse, *args, **kwargs):
    with _verrou:
        permis = _nom(adresse[0]) in _hotes_autorises
    if not permis:
        raise ReseauBloque(_MESSAGE)
    return _originaux["create_connection"](adresse, *args, **kwargs)


def _refuser(*_args, **_kwargs):
    raise ReseauBloque(_MESSAGE)


def activer() -> None:
    """Remplace les points d'entrée réseau de Python par un refus (sauf hôtes autorisés)."""
    global _actif
    if _actif:
        return
    _originaux.update(
        connect=socket.socket.connect,
        connect_ex=socket.socket.connect_ex,
        sendto=socket.socket.sendto,
        create_connection=socket.create_connection,
        getaddrinfo=socket.getaddrinfo,
    )
    socket.socket.connect = _connect  # type: ignore[method-assign]
    socket.socket.connect_ex = _connect_ex  # type: ignore[method-assign]
    socket.socket.sendto = _refuser  # type: ignore[method-assign]  (aucun UDP)
    socket.create_connection = _create_connection  # type: ignore[assignment]
    socket.getaddrinfo = _getaddrinfo  # type: ignore[assignment]
    _actif = True


def est_actif() -> bool:
    return _actif


@contextmanager
def autoriser(*hotes: str):
    """Ouvre l'accès à ces hôtes seulement, le temps du bloc `with`."""
    noms = {_nom(h) for h in hotes}
    with _verrou:
        _hotes_autorises.update(noms)
    try:
        yield
    finally:
        with _verrou:
            _hotes_autorises.difference_update(noms)
            if not _hotes_autorises:
                _ips_autorisees.clear()
