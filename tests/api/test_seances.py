"""Tests des routes /seances et de la frise /lois/{id}/seances.

Les données sont fictives (tests/api/donnees.py).
"""

from fastapi.testclient import TestClient
from sqlalchemy import Connection, insert

from db.modeles import Dossier, Intervention, Seance


def ordres(reponse) -> list[int]:
    assert reponse.status_code == 200, reponse.json()
    return [i["ordre"] for i in reponse.json()["resultats"]]


def test_detail_seance(client: TestClient, debats: Connection) -> None:
    seance = client.get("/api/v1/seances/S_MARS").json()
    assert seance["debut"].startswith("2026-03-31T21:30:00")
    assert seance["url_compte_rendu"] == "https://exemple.fr/cr-mars"
    assert seance["nb_interventions"] == 3
    assert seance["points"] == [
        {
            "id": "S_MARS-P1",
            "numero": 1,
            "titre": "Projet de loi relatif aux forêts",
            "loi": {"id": "DLR_F", "titre": "Projet de loi relatif aux forêts"},
            "nb_interventions": 1,
        }
    ]
    sans_point = client.get("/api/v1/seances/S_AVRIL").json()
    assert sans_point["points"] == [] and sans_point["nb_interventions"] == 1


def test_seance_introuvable(client: TestClient, debats: Connection) -> None:
    for url in ("/api/v1/seances/S_INCONNUE", "/api/v1/seances/S_INCONNUE/interventions"):
        reponse = client.get(url)
        assert reponse.status_code == 404
        assert reponse.json()["error"]["message"] == "Séance introuvable : S_INCONNUE"


def test_interventions_dans_l_ordre(client: TestClient, debats: Connection) -> None:
    reponse = client.get("/api/v1/seances/S_MARS/interventions")
    assert ordres(reponse) == [1, 2, 3]
    derniere = reponse.json()["resultats"][2]
    assert derniere["texte"] == "Et la forêt <privée> ?"  # texte brut
    assert derniere["texte_surligne"] is None
    assert derniere["groupe"] == {"id": "PO_B", "sigle": "GB", "couleur": "#222222"}
    assert reponse.json()["resultats"][1]["point_id"] == "S_MARS-P1"


def test_filtres_et_recherche_gardent_l_ordre(client: TestClient, debats: Connection) -> None:
    assert ordres(client.get("/api/v1/seances/S_MARS/interventions", params={"groupe": "PO_B"})) == [3]
    assert ordres(client.get("/api/v1/seances/S_MARS/interventions", params={"depute": "PA_1"})) == [2]

    reponse = client.get("/api/v1/seances/S_MARS/interventions", params={"q": "forêt"})
    # Le discours d'Alice (ordre 2) est plus pertinent, mais la séance se lit dans l'ordre.
    assert ordres(reponse) == [2, 3]
    assert reponse.json()["resultats"][1]["texte_surligne"] == "Et la <mark>forêt</mark> &lt;privée&gt; ?"


def test_pagination_dans_l_ordre(client: TestClient, debats: Connection) -> None:
    vus, curseur = [], None
    while True:
        corps = client.get("/api/v1/seances/S_MARS/interventions", params={"limit": 1, "cursor": curseur}).json()
        vus += [i["ordre"] for i in corps["resultats"]]
        curseur = corps["next_cursor"]
        if curseur is None:
            break
    assert vus == [1, 2, 3]


def test_frise_d_une_loi(client: TestClient, debats: Connection) -> None:
    debats.execute(
        insert(Seance).values(id="S_JUIN", legislature=17, debut="2026-06-10T15:00:00+02:00")
    )
    debats.execute(
        insert(Intervention).values(
            seance_id="S_JUIN", ordre=1, dossier_id="DLR_F", qualite="ministre",
            orateur_libelle="Mme la ministre", texte="Le texte revient devant vous.",
        )
    )

    frise = client.get("/api/v1/lois/DLR_F/seances").json()

    # De la plus récente à la plus ancienne ; seules les interventions sur la loi sont comptées.
    assert [(s["id"], s["nb_interventions"]) for s in frise] == [("S_JUIN", 1), ("S_MARS", 2)]
    assert frise[1]["type"] == "seance_publique"


def test_frise_vide_ou_loi_introuvable(client: TestClient, debats: Connection) -> None:
    debats.execute(
        insert(Dossier).values(
            id="DLR_VIDE", legislature=17, titre_officiel="Proposition de loi jamais débattue", type="proposition"
        )
    )
    assert client.get("/api/v1/lois/DLR_VIDE/seances").json() == []
    reponse = client.get("/api/v1/lois/DLR_INCONNU/seances")
    assert reponse.status_code == 404
    assert reponse.json()["error"]["message"] == "Loi introuvable : DLR_INCONNU"
