"""Tests du moteur : lancer avec  python -m pytest -q  depuis le dossier du projet."""

from __future__ import annotations

import json
import socket

import pytest

from agent_ready import empreintes as emp
from agent_ready import garde_reseau
from agent_ready.agents import charger_agents, cle_agent
from agent_ready.config import Reglages
from agent_ready.detecteur import (
    SEUIL_CONFIRME,
    SEUIL_INCERTAIN,
    Analyse,
    AnalyseurEcran,
    Etat,
    MachineEtats,
    charger_regles,
    jetons,
    similarite_expression,
)
from tests import ecrans_synthetiques as ecr


# ----------------------------------------------------------------- outils
@pytest.fixture(scope="module")
def moteur():
    from agent_ready.ocr import MoteurOCR

    return MoteurOCR(fils=2)


@pytest.fixture(scope="module")
def analyseur(moteur, tmp_path_factory):
    regles = charger_regles(tmp_path_factory.mktemp("cfg") / "absent.json")
    noms = [a.nom for a in charger_agents(tmp_path_factory.mktemp("cfg2") / "absent.json")]
    return AnalyseurEcran(moteur, regles, noms)


# --------------------------------------------------------- texte et règles
def test_normalisation_et_confusions():
    assert jetons("Partie trouvée !") == ["PARTIE", "TROUVEE"]
    assert jetons("L0CK 1N") == ["LOCK", "IN"]
    assert jetons("KAY/O") == ["KAY", "O"]


def test_pas_de_correspondance_au_milieu_d_un_mot():
    assert similarite_expression(jetons("LOCK IN"), jetons("BLOCK INCOMING")) < 0.8
    assert similarite_expression(jetons("LOCK IN"), jetons("LOCKIN")) == 1.0
    assert similarite_expression(jetons("MATCH FOUND"), jetons("MATCHFOUND")) == 1.0
    assert similarite_expression(jetons("MATCH FOUND"), jetons("MATCH FOUNO")) >= 0.85


# -------------------------------------------------------------- écrans OCR
def test_match_trouve(analyseur):
    a = analyseur.analyser(ecr.match_trouve())
    assert a.score_match >= SEUIL_CONFIRME, a.indices
    assert a.score_selection < SEUIL_INCERTAIN, a.indices


def test_match_trouve_francais(analyseur):
    a = analyseur.analyser(ecr.match_trouve(titre="PARTIE TROUVÉE"))
    assert a.score_match >= SEUIL_CONFIRME, (a.textes, a.indices)


@pytest.mark.parametrize("graine,teinte,survol", [
    (3, (22, 30, 44), None),
    (11, (60, 40, 30), "Jett"),
    (12, (25, 55, 45), "Omen"),
])
def test_selection(analyseur, graine, teinte, survol):
    a = analyseur.analyser(ecr.selection(graine, teinte, survol))
    assert a.score_selection >= SEUIL_CONFIRME, (a.textes, a.indices)
    assert a.score_match < SEUIL_INCERTAIN


def test_selection_francais(analyseur):
    a = analyseur.analyser(ecr.selection(bouton="VERROUILLER"))
    assert a.score_selection >= SEUIL_CONFIRME, (a.textes, a.indices)


def test_file_attente(analyseur):
    a = analyseur.analyser(ecr.lobby())
    assert a.score_file >= SEUIL_CONFIRME, (a.textes, a.indices)
    assert a.score_selection < SEUIL_INCERTAIN and a.score_match < SEUIL_INCERTAIN


@pytest.mark.parametrize("fabrique", [ecr.en_jeu, ecr.bureau])
def test_negatifs(analyseur, fabrique):
    a = analyseur.analyser(fabrique())
    assert a.score_selection < SEUIL_INCERTAIN, (a.textes, a.indices)
    assert a.score_match < SEUIL_INCERTAIN, (a.textes, a.indices)


def test_ecran_ambigu_donne_non_confirme(analyseur):
    """Des noms d'agents sans bouton : indice faible -> jamais confirmé seul."""
    a = analyseur.analyser(ecr.chargement())
    assert SEUIL_INCERTAIN <= a.score_selection < SEUIL_CONFIRME, (a.textes, a.indices)
    machine = MachineEtats()
    for t in range(6):
        tr = machine.mettre_a_jour(a, float(t))
        assert tr.etat == Etat.NON_CONFIRME
        assert "selection_ouverte" not in tr.evenements


# -------------------------------------------------------------- empreintes
def test_empreintes_robustes_et_discriminantes():
    ref = emp.calculer(ecr.selection(3, (22, 30, 44), None), "selection")
    meme_ecran = [
        emp.calculer(ecr.selection(21, (60, 40, 30), "Jett"), "selection"),
        emp.calculer(ecr.selection(22, (25, 55, 45), "Viper"), "selection"),
    ]
    autres = [
        emp.calculer(f(), "selection") for f in (ecr.lobby, ecr.match_trouve, ecr.en_jeu, ecr.bureau, ecr.chargement)
    ]
    for e in meme_ecran:
        assert emp.similarite(ref, e) >= 0.90, emp.similarite(ref, e)
    for e in autres:
        assert emp.similarite(ref, e) < 0.80, emp.similarite(ref, e)
    assert emp.depuis_hex(emp.vers_hex(ref)) == ref and len(emp.vers_hex(ref)) == 64


def test_detection_sans_ocr_par_empreinte(tmp_path):
    regles = charger_regles(tmp_path / "absent.json")
    analyseur = AnalyseurEcran(None, regles, [])
    analyseur.definir_empreintes({
        "selection": [emp.vers_hex(emp.calculer(ecr.selection(3), "selection"))],
        "match_trouve": [emp.vers_hex(emp.calculer(ecr.match_trouve(), "match_trouve"))],
    })
    a = analyseur.analyser(ecr.selection(31, (50, 45, 30), "Sage"))
    assert a.score_selection >= SEUIL_CONFIRME, a.indices
    assert analyseur.analyser(ecr.bureau()).score_selection == 0.0
    assert analyseur.analyser(ecr.match_trouve(graine=9)).score_match >= SEUIL_CONFIRME


# --------------------------------------------------------- machine à états
def _a(sel=0.0, match=0.0, file=0.0) -> Analyse:
    return Analyse(score_match=match, score_selection=sel, score_file=file)


def test_sequence_complete():
    m = MachineEtats()
    t = 0.0
    assert m.mettre_a_jour(_a(file=0.9), t).file_attente
    t += 1
    tr = m.mettre_a_jour(_a(match=0.9), t)
    assert tr.etat == Etat.ATTENTE  # un seul cliché : pas encore confirmé
    t += 0.5
    tr = m.mettre_a_jour(_a(match=0.9), t)
    assert tr.etat == Etat.MATCH_TROUVE and tr.evenements == ["match_trouve"]
    t += 0.5
    assert m.mettre_a_jour(_a(), t).etat == Etat.MATCH_TROUVE  # maintenu quelques secondes
    t += 0.5
    tr = m.mettre_a_jour(_a(sel=0.95), t)
    assert tr.etat == Etat.NON_CONFIRME and not tr.evenements
    t += 0.5
    tr = m.mettre_a_jour(_a(sel=0.95), t)
    assert tr.etat == Etat.SELECTION and tr.evenements == ["selection_ouverte"]
    # Le bouton disparaît après le verrouillage mais il reste des indices : on reste en sélection.
    for _ in range(5):
        t += 1
        tr = m.mettre_a_jour(_a(sel=0.5), t)
        assert tr.etat == Etat.SELECTION and not tr.evenements
    evenements = []
    for _ in range(4):
        t += 1
        evenements += m.mettre_a_jour(_a(), t).evenements
    assert evenements == ["selection_terminee"] and m.etat == Etat.ATTENTE


def test_pas_d_alerte_sur_un_seul_cliche():
    m = MachineEtats()
    assert m.mettre_a_jour(_a(sel=0.99), 0).etat == Etat.NON_CONFIRME
    tr = m.mettre_a_jour(_a(), 1)
    assert tr.etat == Etat.ATTENTE and not tr.evenements


def test_anti_repetition():
    m = MachineEtats()
    ev = m.mettre_a_jour(_a(sel=0.9), 0).evenements + m.mettre_a_jour(_a(sel=0.9), 1).evenements
    assert ev == ["selection_ouverte"]
    for t in range(2, 6):
        m.mettre_a_jour(_a(), t)
    ev = m.mettre_a_jour(_a(sel=0.9), 10).evenements + m.mettre_a_jour(_a(sel=0.9), 11).evenements
    assert ev == []  # trop tôt : pas de deuxième alerte
    for t in range(12, 16):
        m.mettre_a_jour(_a(), t)
    ev = m.mettre_a_jour(_a(sel=0.9), 200).evenements + m.mettre_a_jour(_a(sel=0.9), 201).evenements
    assert ev == ["selection_ouverte"]


# ------------------------------------------------------- réglages et agents
def test_reglages_robustes(tmp_path):
    chemin = tmp_path / "reglages.json"
    chemin.write_text("{ ceci n'est pas du json", encoding="utf-8")
    assert Reglages.charger(chemin).agent_prefere == "Jett"
    chemin.write_text(json.dumps({
        "agent_prefere": "Sage", "detection_active": "oui", "coin_fiche": "milieu",
        "veille_minutes": 7, "empreintes": {"selection": ["zz", "a" * 64]}, "mot_de_passe": "x",
    }), encoding="utf-8")
    r = Reglages.charger(chemin)
    assert r.agent_prefere == "Sage" and r.detection_active is False
    assert r.coin_fiche == "haut-droite" and r.veille_minutes == 10
    assert r.empreintes["selection"] == ["a" * 64]
    r.enregistrer(chemin)
    contenu = json.loads(chemin.read_text(encoding="utf-8"))
    assert "mot_de_passe" not in contenu


def test_agents_et_ajout_perso(tmp_path):
    agents = charger_agents(tmp_path / "absent.json")
    assert len(agents) == 30 and len({a.cle for a in agents}) == 30
    assert len({a.sigle for a in agents}) == 30
    perso = tmp_path / "agents.json"
    perso.write_text(json.dumps({"agents": [{"nom": "Nouvelle", "role": "Initiateur"}], "retirer": ["Iso"]}),
                     encoding="utf-8")
    agents = charger_agents(perso)
    cles = {a.cle for a in agents}
    assert "nouvelle" in cles and "iso" not in cles and cle_agent("KAY/O") == "kayo"


# ------------------------------------------------------------- garde réseau
def test_garde_reseau_bloque_tout():
    garde_reseau.activer()
    with pytest.raises(garde_reseau.ReseauBloque):
        socket.create_connection(("example.com", 443), timeout=1)
    with pytest.raises(garde_reseau.ReseauBloque):
        socket.getaddrinfo("example.com", 443)
    s = socket.socket()
    try:
        with pytest.raises(garde_reseau.ReseauBloque):
            s.connect(("93.184.215.14", 80))
    finally:
        s.close()
