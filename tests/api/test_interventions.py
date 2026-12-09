"""Tests des routes /interventions : recherche, filtres, pagination et détail.

Les données sont fictives (charte de neutralité : aucun propos réel inventé).
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection

from tests.api.donnees import DISCOURS_LONG, id_de

def resultats(client: TestClient, **params: object) -> list[dict]:
    reponse = client.get("/api/v1/interventions", params=params)
    assert reponse.status_code == 200, reponse.json()
    return reponse.json()["resultats"]


def cles(liste: list[dict]) -> list[tuple[str, int]]:
    return [(i["seance_id"], i["ordre"]) for i in liste]


def test_sans_recherche_les_plus_recentes_d_abord(client: TestClient, debats: Connection) -> None:
    liste = resultats(client)
    assert cles(liste) == [("S_AVRIL", 1), ("S_MARS", 3), ("S_MARS", 2), ("S_MARS", 1)]
    # Sans recherche, l'extrait est le début du texte, coupé entre deux mots et échappé.
    assert liste[1]["extrait"] == "Et la forêt &lt;privée&gt; ?"
    long = liste[2]["extrait"]
    assert long.endswith(" …") and len(long) <= 302 and DISCOURS_LONG.startswith(long[:-2])


def test_champs_d_un_resultat(client: TestClient, debats: Connection) -> None:
    alice = resultats(client, depute="PA_1")[0]
    assert alice["orateur"] == {"depute_id": "PA_1", "libelle": "Mme Alice Martin", "qualite": "depute"}
    assert alice["groupe"] == {"id": "PO_A", "sigle": "GA", "couleur": "#111111"}
    assert alice["loi"] == {"id": "DLR_F", "titre": "Projet de loi relatif aux forêts"}
    assert alice["date"].startswith("2026-03-31T21:30:00")  # renvoyée en UTC
    president = resultats(client, du="2026-03-31", au="2026-03-31")[-1]
    assert president["orateur"]["qualite"] == "president" and president["groupe"] is None


def test_recherche_surligne_et_classe_par_pertinence(client: TestClient, debats: Connection) -> None:
    liste = resultats(client, q="foret")
    # Le discours qui traite du sujet passe devant l'interjection, plus courte.
    assert cles(liste) == [("S_MARS", 2), ("S_MARS", 3)]
    assert "<mark>forêts</mark>" in liste[0]["extrait"]
    assert liste[1]["extrait"] == "Et la <mark>forêt</mark> &lt;privée&gt; ?"
    assert resultats(client, q="écoles -rurales") == []


def test_filtres(client: TestClient, debats: Connection) -> None:
    assert cles(resultats(client, loi="DLR_F")) == [("S_MARS", 3), ("S_MARS", 2)]
    assert cles(resultats(client, groupe="PO_B")) == [("S_AVRIL", 1), ("S_MARS", 3)]
    assert cles(resultats(client, q="forêt", groupe="PO_B")) == [("S_MARS", 3)]
    assert cles(resultats(client, depute="PA_2", du="2026-04-01")) == [("S_AVRIL", 1)]


def test_dates_du_calendrier_parisien(client: TestClient, debats: Connection) -> None:
    """La séance du 31 mars à 23 h 30 (Paris) est le 31 mars, bornes incluses."""
    assert {s for s, _ in cles(resultats(client, au="2026-03-31"))} == {"S_MARS"}
    assert {s for s, _ in cles(resultats(client, du="2026-04-01"))} == {"S_AVRIL"}
    assert {s for s, _ in cles(resultats(client, du="2026-04-02", au="2026-04-02"))} == {"S_AVRIL"}


def test_dates_inversees(client: TestClient, debats: Connection) -> None:
    reponse = client.get("/api/v1/interventions", params={"du": "2026-05-01", "au": "2026-04-01"})
    assert reponse.status_code == 422
    assert reponse.json()["error"]["code"] == "parametre_invalide"


@pytest.mark.parametrize("params", [{}, {"q": "forêt or écoles or parole"}])
def test_pagination_complete(client: TestClient, debats: Connection, params: dict) -> None:
    tout = cles(resultats(client, **params))
    vus, curseur = [], None
    while True:
        corps = client.get("/api/v1/interventions", params={**params, "limit": 1, "cursor": curseur}).json()
        vus += cles(corps["resultats"])
        curseur = corps["next_cursor"]
        if curseur is None:
            break
    assert vus == tout and len(vus) == len(set(vus)) >= 3


def test_detail_avec_contexte(client: TestClient, debats: Connection) -> None:
    detail = client.get(f"/api/v1/interventions/{id_de(debats, 'S_MARS', 2)}").json()
    assert detail["texte"] == DISCOURS_LONG  # texte brut, sans échappement ni coupure
    assert detail["article"] == "1er"
    assert detail["seance"]["id"] == "S_MARS"
    assert detail["seance"]["url_compte_rendu"] == "https://exemple.fr/cr-mars"
    assert detail["point"] == {"id": "S_MARS-P1", "titre": "Projet de loi relatif aux forêts"}
    assert detail["groupe"]["sigle"] == "GA" and detail["loi"]["id"] == "DLR_F"
    assert detail["precedente_id"] == id_de(debats, "S_MARS", 1)
    assert detail["suivante_id"] == id_de(debats, "S_MARS", 3)


def test_detail_aux_bords_de_la_seance(client: TestClient, debats: Connection) -> None:
    premiere = client.get(f"/api/v1/interventions/{id_de(debats, 'S_MARS', 1)}").json()
    assert premiere["precedente_id"] is None and premiere["groupe"] is None and premiere["point"] is None
    seule = client.get(f"/api/v1/interventions/{id_de(debats, 'S_AVRIL', 1)}").json()
    assert seule["precedente_id"] is None and seule["suivante_id"] is None


def test_intervention_introuvable(client: TestClient, debats: Connection) -> None:
    reponse = client.get("/api/v1/interventions/0")
    assert reponse.status_code == 404
    assert reponse.json() == {"error": {"code": "not_found", "message": "Intervention introuvable : 0"}}
    assert client.get("/api/v1/interventions/abc").status_code == 422
