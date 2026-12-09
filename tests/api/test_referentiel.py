"""Tests des routes /groupes et /deputes : composition à une date, recherche par nom, mandats.

Les données sont fictives (charte de neutralité).
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, insert

from db.modeles import Appartenance, Depute, Groupe, Legislature


@pytest.fixture
def referentiel(connexion: Connection) -> Connection:
    connexion.execute(
        insert(Legislature),
        [{"numero": 16, "debut": "2022-06-22", "fin": "2024-06-09"}, {"numero": 17, "debut": "2024-07-18", "fin": None}],
    )
    groupe = {"couleur": None, "ordre_hemicycle": None}
    connexion.execute(
        insert(Groupe),
        [
            groupe | {"id": "PO_B", "legislature": 17, "sigle": "GB", "nom": "Groupe B", "ordre_hemicycle": 2},
            groupe | {"id": "PO_A", "legislature": 17, "sigle": "GA", "nom": "Groupe A", "couleur": "#111111", "ordre_hemicycle": 1},
            groupe | {"id": "PO_D", "legislature": 17, "sigle": "GD", "nom": "Groupe dissous", "ordre_hemicycle": 3},
            groupe | {"id": "PO_NI", "legislature": 17, "sigle": "NI", "nom": "Non inscrit", "ordre_hemicycle": 4},
            groupe | {"id": "PO_16", "legislature": 16, "sigle": "G16", "nom": "Groupe de la 16e", "ordre_hemicycle": 1},
        ],
    )
    connexion.execute(
        insert(Depute),
        [
            {"id": f"PA_{nom}", "nom": nom, "prenom": prenom, "circonscription": "Somme (1re)"}
            for nom, prenom in [("Arnaud", "Alice"), ("Bernard", "Bruno"), ("Chevalier", "Chloé"),
                                ("Dupont", "Denis"), ("Écuyer", "Élodie"), ("Fabre", "Fabien"), ("Gautier", "Gaston")]
        ],
    )
    mandats = [
        # Alice : non inscrite quelques jours, puis membre et présidente du groupe A.
        ("Arnaud", "PO_NI", "non_inscrit", "2024-07-08", "2024-07-18"),
        ("Arnaud", "PO_A", "membre", "2024-07-19", None),
        ("Arnaud", "PO_A", "president", "2024-07-19", None),
        ("Bernard", "PO_A", "apparente", "2024-07-19", None),
        # Chloé change de groupe : B puis A.
        ("Chevalier", "PO_B", "membre", "2024-07-19", "2025-03-01"),
        ("Chevalier", "PO_A", "membre", "2025-03-02", None),
        # Denis quitte l'Assemblée : il n'est plus en mandat, son dernier groupe reste B.
        ("Dupont", "PO_B", "membre", "2024-07-19", "2025-06-30"),
        # Élodie : son groupe est dissous, elle rejoint B.
        ("Écuyer", "PO_D", "membre", "2024-07-19", "2025-01-01"),
        ("Écuyer", "PO_B", "membre", "2025-01-02", None),
        ("Fabre", "PO_NI", "non_inscrit", "2024-07-08", None),
        # Gaston, député de la 16e, jusqu'au dernier jour de la législature.
        ("Gautier", "PO_16", "membre", "2022-06-28", "2024-06-09"),
    ]
    connexion.execute(
        insert(Appartenance),
        [
            {"id": f"PM_{i}", "depute_id": f"PA_{nom}", "groupe_id": groupe_id, "qualite": qualite, "debut": debut, "fin": fin}
            for i, (nom, groupe_id, qualite, debut, fin) in enumerate(mandats)
        ],
    )
    return connexion


def test_groupes_et_composition(client: TestClient, referentiel: Connection) -> None:
    groupes = client.get("/api/v1/groupes").json()  # la législature la plus récente

    assert [g["sigle"] for g in groupes] == ["GA", "GB", "GD", "NI"]  # ordre de l'hémicycle
    a, b, dissous, ni = groupes
    # La présidente n'est comptée qu'une fois ; Chloé, arrivée de B, est comptée dans A.
    assert (a["nb_membres"], a["nb_apparentes"]) == (3, 1)
    assert a["president"] == {"id": "PA_Arnaud", "nom": "Arnaud", "prenom": "Alice"}
    assert (b["nb_membres"], b["president"]) == (1, None)  # Denis est sorti
    assert dissous["nb_membres"] == 0  # un groupe dissous reste listé
    assert ni["nb_membres"] == 1


def test_legislature_terminee_composee_a_son_dernier_jour(client: TestClient, referentiel: Connection) -> None:
    groupes = client.get("/api/v1/groupes", params={"legislature": 16}).json()
    assert [(g["sigle"], g["nb_membres"]) for g in groupes] == [("G16", 1)]

    reponse = client.get("/api/v1/groupes", params={"legislature": 99})
    assert reponse.status_code == 404
    assert reponse.json()["error"]["message"] == "Législature inconnue : 99"


def test_fiche_groupe(client: TestClient, referentiel: Connection) -> None:
    fiche = client.get("/api/v1/groupes/PO_A").json()

    assert [m["nom"] for m in fiche["membres"]] == ["Arnaud", "Bernard", "Chevalier"]
    assert [m["qualite"] for m in fiche["membres"]] == ["membre", "apparente", "membre"]
    assert fiche["membres"][2]["depuis"] == "2025-03-02"
    assert fiche["nb_membres"] == 3 and fiche["president"]["nom"] == "Arnaud"

    reponse = client.get("/api/v1/groupes/PO_INCONNU")
    assert reponse.status_code == 404
    assert reponse.json()["error"]["message"] == "Groupe introuvable : PO_INCONNU"


def noms(client: TestClient, **params: object) -> list[str]:
    reponse = client.get("/api/v1/deputes", params=params)
    assert reponse.status_code == 200, reponse.json()
    return [d["nom"] for d in reponse.json()["resultats"]]


def test_liste_des_deputes(client: TestClient, referentiel: Connection) -> None:
    deputes = client.get("/api/v1/deputes").json()["resultats"]

    # Les accents sont triés comme dans un dictionnaire : Écuyer entre Dupont et Fabre.
    assert [d["nom"] for d in deputes] == ["Arnaud", "Bernard", "Chevalier", "Dupont", "Écuyer", "Fabre"]
    chloe, denis = deputes[2], deputes[3]
    assert chloe["groupe"] == {"id": "PO_A", "sigle": "GA", "couleur": "#111111"} and chloe["en_mandat"]
    assert denis["groupe"]["id"] == "PO_B" and not denis["en_mandat"]


def test_recherche_par_nom(client: TestClient, referentiel: Connection) -> None:
    assert noms(client, q="ecuyer") == ["Écuyer"]  # accents et casse ignorés
    assert noms(client, q="Élodie Écuyer") == ["Écuyer"]
    assert noms(client, q="ECUYER elodie") == ["Écuyer"]  # nom puis prénom
    assert noms(client, q="%") == []  # un joker saisi est pris à la lettre


def test_filtres_des_deputes(client: TestClient, referentiel: Connection) -> None:
    assert noms(client, groupe="PO_B") == ["Dupont", "Écuyer"]
    assert noms(client, groupe="PO_B", en_mandat=True) == ["Écuyer"]
    assert noms(client, en_mandat=False) == ["Dupont"]
    assert noms(client, legislature=16) == ["Gautier"]


def test_pagination_des_deputes(client: TestClient, referentiel: Connection) -> None:
    vus, curseur = [], None
    while True:
        corps = client.get("/api/v1/deputes", params={"limit": 2, "cursor": curseur}).json()
        vus += [d["nom"] for d in corps["resultats"]]
        curseur = corps["next_cursor"]
        if curseur is None:
            break
    assert vus == ["Arnaud", "Bernard", "Chevalier", "Dupont", "Écuyer", "Fabre"]


def test_fiche_depute(client: TestClient, referentiel: Connection) -> None:
    chloe = client.get("/api/v1/deputes/PA_Chevalier").json()
    assert chloe["groupe"]["sigle"] == "GA" and chloe["en_mandat"]
    assert [(m["groupe"]["sigle"], m["fin"]) for m in chloe["mandats"]] == [("GA", None), ("GB", "2025-03-01")]

    alice = client.get("/api/v1/deputes/PA_Arnaud").json()
    assert alice["groupe"]["sigle"] == "GA"  # la présidence ne compte pas comme un groupe à part
    assert {m["qualite"] for m in alice["mandats"]} == {"president", "membre", "non_inscrit"}

    denis = client.get("/api/v1/deputes/PA_Dupont").json()
    assert denis["groupe"]["sigle"] == "GB" and not denis["en_mandat"]

    reponse = client.get("/api/v1/deputes/PA_INCONNU")
    assert reponse.status_code == 404
    assert reponse.json()["error"]["message"] == "Député introuvable : PA_INCONNU"
