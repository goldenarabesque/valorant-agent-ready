"""Network guard: blocks every outgoing connection made from Python code.

The app needs no network access to detect the screen. The guard is turned on
at the very start: if a library still tried to connect (download, telemetry…),
the attempt would fail. No image can leave the PC this way.

Exceptions: `autoriser(...)` opens access to a few named hosts for the
duration of a request (new agents on valorant-api.com, app updates on GitHub).
Every other host stays blocked, and access closes right after.
"""

from __future__ import annotations

import socket
import threading
from contextlib import contextmanager


class ReseauBloque(OSError):
    """Raised when code tries to use the network."""


_actif = False
_MESSAGE = (
    "VALORANT Agent Ready works offline: "
    "no network connection is allowed."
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
    """Replaces Python's network entry points with a refusal (except allowed hosts)."""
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
    socket.socket.sendto = _refuser  # type: ignore[method-assign]  (no UDP)
    socket.create_connection = _create_connection  # type: ignore[assignment]
    socket.getaddrinfo = _getaddrinfo  # type: ignore[assignment]
    _actif = True


def est_actif() -> bool:
    return _actif


@contextmanager
def autoriser(*hotes: str):
    """Opens access to these hosts only, for the duration of the `with` block."""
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
