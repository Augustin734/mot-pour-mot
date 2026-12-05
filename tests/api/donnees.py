"""Débats fictifs partagés par les tests de l'API (charte de neutralité : aucun propos réel inventé)."""

from sqlalchemy import Connection, insert, select

from db.modeles import Depute, Dossier, Groupe, Intervention, Legislature, PointOdj, Seance

DISCOURS_LONG = (
    "Les forêts couvrent un tiers du territoire. Protéger les forêts, c'est protéger l'eau, "
    "les sols et la biodiversité. Ce texte donne aux communes les moyens d'entretenir leurs forêts. "
) * 3


def inserer_debats(connexion: Connection) -> None:
    """Deux séances fictives : l'une sur une loi relative aux forêts, l'autre hors loi."""
    connexion.execute(insert(Legislature).values(numero=17, debut="2024-07-18"))
    connexion.execute(
        insert(Groupe),
        [
            {"id": "PO_A", "legislature": 17, "sigle": "GA", "nom": "Groupe A", "couleur": "#111111"},
            {"id": "PO_B", "legislature": 17, "sigle": "GB", "nom": "Groupe B", "couleur": "#222222"},
        ],
    )
    connexion.execute(
        insert(Depute),
        [
            {"id": "PA_1", "nom": "Martin", "prenom": "Alice"},
            {"id": "PA_2", "nom": "Durand", "prenom": "Bruno"},
        ],
    )
    connexion.execute(
        insert(Dossier).values(
            id="DLR_F", legislature=17, titre_officiel="Projet de loi relatif aux forêts", type="projet"
        )
    )
    connexion.execute(
        insert(Seance),
        [
            # 31 mars à 23 h 30 à Paris : encore le 31 mars, même si c'est le 31 à 21 h 30 en UTC.
            {"id": "S_MARS", "legislature": 17, "debut": "2026-03-31T23:30:00+02:00",
             "url_compte_rendu": "https://exemple.fr/cr-mars"},
            {"id": "S_AVRIL", "legislature": 17, "debut": "2026-04-02T15:00:00+02:00", "url_compte_rendu": None},
        ],
    )
    connexion.execute(
        insert(PointOdj).values(id="S_MARS-P1", seance_id="S_MARS", numero=1, dossier_id="DLR_F",
                                titre="Projet de loi relatif aux forêts")
    )
    # Un insert groupé prend les colonnes de la première ligne : toutes les lignes ont les mêmes clés.
    commun = {"point_id": None, "dossier_id": None, "depute_id": None, "groupe_id": None, "nb_mots": None,
              "article": None}
    connexion.execute(
        insert(Intervention),
        [
            commun | {"seance_id": "S_MARS", "ordre": 1, "qualite": "president", "orateur_libelle": "M. le président",
                      "texte": "La parole est à Mme Alice Martin."},
            commun | {"seance_id": "S_MARS", "ordre": 2, "point_id": "S_MARS-P1", "dossier_id": "DLR_F",
                      "depute_id": "PA_1", "groupe_id": "PO_A", "qualite": "depute",
                      "orateur_libelle": "Mme Alice Martin", "texte": DISCOURS_LONG, "nb_mots": 90,
                      "article": "1er"},
            commun | {"seance_id": "S_MARS", "ordre": 3, "dossier_id": "DLR_F", "depute_id": "PA_2",
                      "groupe_id": "PO_B", "qualite": "depute", "orateur_libelle": "M. Bruno Durand",
                      "texte": "Et la forêt <privée> ?", "nb_mots": 4},
            commun | {"seance_id": "S_AVRIL", "ordre": 1, "depute_id": "PA_2", "groupe_id": "PO_B",
                      "qualite": "depute", "orateur_libelle": "M. Bruno Durand",
                      "texte": "Parlons des écoles rurales et de leurs moyens.", "nb_mots": 8},
        ],
    )


def id_de(connexion: Connection, seance: str, ordre: int) -> int:
    return connexion.scalar(
        select(Intervention.id).where(Intervention.seance_id == seance, Intervention.ordre == ordre)
    )
