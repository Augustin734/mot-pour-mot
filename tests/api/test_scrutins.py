"""Tests de la route /scrutins/{id} : tableau par groupe, dissidents et votes par député.

Les données sont fictives (charte de neutralité : aucun vote réel inventé).
"""

from collections import Counter

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, insert

from api.scrutins import position_du_groupe
from db.modeles import Depute, Dossier, Groupe, Legislature, Scrutin, Vote


@pytest.mark.parametrize(
    ("votes", "attendu"),
    [
        ({"pour": 3, "contre": 1}, "pour"),
        ({"contre": 17, "abstention": 4}, "contre"),
        ({"pour": 2, "contre": 2, "abstention": 1}, "divise"),  # égalité en tête
        ({"pour": 1, "contre": 1, "abstention": 3}, "abstention"),
        ({"non_votant": 4}, "pas_exprime"),  # ne pas voter n'est pas une position
        ({}, "pas_exprime"),
    ],
)
def test_position_du_groupe(votes: dict, attendu: str) -> None:
    assert position_du_groupe(Counter(votes)) == attendu


@pytest.fixture
def scrutin(connexion: Connection) -> Connection:
    connexion.execute(insert(Legislature).values(numero=17, debut="2024-07-18"))
    connexion.execute(
        insert(Groupe),
        [
            # Insérés dans le désordre : la réponse suit l'ordre de l'hémicycle.
            {"id": "PO_B", "legislature": 17, "sigle": "GB", "nom": "Groupe B", "couleur": "#222222", "ordre_hemicycle": 3},
            {"id": "PO_NI", "legislature": 17, "sigle": "NI", "nom": "Non inscrit", "couleur": None, "ordre_hemicycle": 4},
            {"id": "PO_A", "legislature": 17, "sigle": "GA", "nom": "Groupe A", "couleur": "#111111", "ordre_hemicycle": 1},
            {"id": "PO_C", "legislature": 17, "sigle": "GC", "nom": "Groupe C", "couleur": "#333333", "ordre_hemicycle": 2},
        ],
    )
    membres = {
        "PO_A": ["Arnaud", "Bernard", "Cyril", "Dumas", "Eymard", "Ferry"],
        "PO_B": ["Fabre", "Garnier", "Hamon", "Ibert"],
        "PO_C": ["Kahn", "Lemaire", "Moreau"],
        "PO_NI": ["Jourdan"],
    }
    connexion.execute(
        insert(Depute),
        [{"id": f"PA_{nom}", "nom": nom, "prenom": "Camille"} for noms in membres.values() for nom in noms],
    )
    connexion.execute(
        insert(Dossier).values(id="DLR_X", legislature=17, titre_officiel="Projet de loi fictif", type="projet")
    )
    connexion.execute(
        insert(Scrutin).values(
            id="VT_1", numero=1, date="2026-04-02", objet="l'ensemble du projet de loi fictif",
            type="solennel", resultat="adopte", dossier_id="DLR_X", seance_id=None,
            pour=5, contre=3, abstentions=5, non_votants=1,
        )
    )
    positions = {
        # Groupe A : pour, avec un dissident (contre) ; s'abstenir ou ne pas voter n'est pas
        # une dissidence.
        "Arnaud": "pour", "Bernard": "pour", "Cyril": "pour", "Dumas": "contre", "Eymard": "non_votant",
        "Ferry": "abstention",
        # Groupe C : abstention ; voter pour n'est alors pas voter contre son groupe.
        "Kahn": "abstention", "Lemaire": "abstention", "Moreau": "pour",
        # Groupe B : autant de contre que d'abstentions, donc divisé, sans dissident.
        "Fabre": "contre", "Garnier": "abstention", "Hamon": "contre", "Ibert": "abstention",
        "Jourdan": "pour",
    }
    groupe_de = {nom: groupe for groupe, noms in membres.items() for nom in noms}
    connexion.execute(
        insert(Vote),
        [
            {"scrutin_id": "VT_1", "depute_id": f"PA_{nom}", "groupe_id": groupe_de[nom],
             "position": position, "par_delegation": nom == "Cyril"}
            for nom, position in positions.items()
        ],
    )
    return connexion


def test_resultat_d_un_scrutin(client: TestClient, scrutin: Connection) -> None:
    corps = client.get("/api/v1/scrutins/VT_1").json()

    assert corps["objet"] == "l'ensemble du projet de loi fictif"
    assert (corps["resultat"], corps["pour"], corps["contre"]) == ("adopte", 5, 3)
    assert corps["loi"] == {"id": "DLR_X", "titre": "Projet de loi fictif"}
    assert [g["sigle"] for g in corps["groupes"]] == ["GA", "GC", "GB", "NI"]  # ordre de l'hémicycle


def test_tableau_par_groupe_et_dissidents(client: TestClient, scrutin: Connection) -> None:
    a, c, b, ni = client.get("/api/v1/scrutins/VT_1").json()["groupes"]

    assert (a["position"], a["pour"], a["contre"], a["abstentions"], a["non_votants"]) == ("pour", 3, 1, 1, 1)
    # Seul Dumas a voté contre son groupe : Ferry (abstention) et Eymard (non-votant) non.
    assert a["dissidents"] == [
        {"depute_id": "PA_Dumas", "nom": "Dumas", "prenom": "Camille", "position": "contre"}
    ]
    # Un groupe qui s'abstient n'a pas de position à contredire.
    assert c["position"] == "abstention" and c["dissidents"] == []
    assert b["position"] == "divise" and b["dissidents"] == []
    # Les non-inscrits ne forment pas un groupe : ni position commune, ni dissidents.
    assert ni["position"] is None and ni["dissidents"] == [] and ni["pour"] == 1


def test_votes_par_depute_pour_l_hemicycle(client: TestClient, scrutin: Connection) -> None:
    votes = client.get("/api/v1/scrutins/VT_1").json()["votes"]

    assert len(votes) == 14
    # Groupes de gauche à droite, puis noms : l'ordre où dessiner les sièges.
    assert [v["nom"] for v in votes[:7]] == ["Arnaud", "Bernard", "Cyril", "Dumas", "Eymard", "Ferry", "Kahn"]
    assert votes[-1] == {
        "depute_id": "PA_Jourdan", "nom": "Jourdan", "prenom": "Camille",
        "groupe_id": "PO_NI", "position": "pour", "par_delegation": False,
    }
    assert [v["par_delegation"] for v in votes].count(True) == 1


def test_scrutin_introuvable(client: TestClient, scrutin: Connection) -> None:
    reponse = client.get("/api/v1/scrutins/VT_INCONNU")
    assert reponse.status_code == 404
    assert reponse.json() == {"error": {"code": "not_found", "message": "Scrutin introuvable : VT_INCONNU"}}
