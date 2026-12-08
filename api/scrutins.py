"""Route du résultat d'un scrutin : décompte, tableau par groupe, dissidents et votes par député.

Position d'un groupe et dissidents, calculés à partir des votes nominatifs, avec la même
règle pour tous les groupes (charte de neutralité) :
- la position du groupe est celle (pour, contre, abstention) qu'ont choisie le plus de ses
  membres ; en cas d'égalité en tête, le groupe est « divise » ; sans aucun vote exprimé,
  « pas_exprime » ;
- un dissident est un membre qui a voté contre la position de son groupe : pour quand le
  groupe vote contre, contre quand il vote pour (décidé par l'auteur le 8 décembre 2026).
  S'abstenir, ne pas prendre part au vote ou être absent n'est pas une dissidence, et un
  groupe qui s'abstient ou qui est divisé n'a pas de dissidents ;
- les non-inscrits ne forment pas un groupe : ni position commune, ni dissidents.

Le champ positionMajoritaire de l'open data n'est pas repris : il contredit les décomptes
de l'AN elle-même pour environ 3 % des groupes de la 17e (ex. 17 contre et 4 abstentions
donnés « abstention ») et vaut « pour » quand aucun membre n'a voté.
"""

from collections import Counter
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.base import session
from api.interventions import LoiCourte, en_loi
from db.modeles import Depute, Dossier, Groupe, Scrutin, Vote

routeur = APIRouter(prefix="/scrutins", tags=["Scrutins"])

POSITIONS_EXPRIMEES = ("pour", "contre", "abstention")
# Vote d'un dissident selon la position de son groupe : seul le vote opposé compte.
VOTE_OPPOSE = {"pour": "contre", "contre": "pour"}
# Sigle de l'organe qui regroupe les députés non inscrits dans l'open data de l'AN.
SIGLE_NON_INSCRITS = "NI"


class VoteDepute(BaseModel):
    depute_id: str
    nom: str
    prenom: str
    groupe_id: str
    position: str  # pour, contre, abstention, non_votant
    par_delegation: bool


class Dissident(BaseModel):
    depute_id: str
    nom: str
    prenom: str
    position: str


class GroupeScrutin(BaseModel):
    id: str
    sigle: str
    nom: str
    couleur: str | None
    ordre_hemicycle: int | None
    position: str | None  # pour, contre, divise, pas_exprime ; vide pour les non-inscrits
    pour: int
    contre: int
    abstentions: int
    non_votants: int
    dissidents: list[Dissident]


class DetailScrutin(BaseModel):
    id: str
    numero: int | None
    date: date | None
    objet: str
    type: str
    resultat: str
    pour: int
    contre: int
    abstentions: int
    non_votants: int
    seance_id: str | None
    loi: LoiCourte | None
    groupes: list[GroupeScrutin]  # ordre de l'hémicycle, de gauche à droite
    votes: list[VoteDepute]  # ordre de l'hémicycle, puis nom : de quoi dessiner l'hémicycle


def position_du_groupe(positions: Counter) -> str:
    """Position majoritaire parmi les votes exprimés (pour, contre, abstention)."""
    exprimes = {p: positions[p] for p in POSITIONS_EXPRIMEES}
    maximum = max(exprimes.values())
    if maximum == 0:
        return "pas_exprime"
    en_tete = [p for p, n in exprimes.items() if n == maximum]
    return en_tete[0] if len(en_tete) == 1 else "divise"


@routeur.get("/{id}", summary="Résultat d'un scrutin : groupes, dissidents et votes par député")
def lire_scrutin(
    db: Annotated[Session, Depends(session)],
    id: Annotated[str, Path(description="Identifiant AN du scrutin (VTANR…)")],
) -> DetailScrutin:
    scrutin = db.get(Scrutin, id)
    if scrutin is None:
        raise HTTPException(404, f"Scrutin introuvable : {id}")
    dossier = db.get(Dossier, scrutin.dossier_id) if scrutin.dossier_id else None

    # Une ligne par député : au plus 577, le calcul par groupe se fait en Python.
    lignes = db.execute(
        select(Vote, Depute.nom, Depute.prenom, Groupe)
        .join(Depute, Vote.depute_id == Depute.id)
        .join(Groupe, Vote.groupe_id == Groupe.id)
        .where(Vote.scrutin_id == id)
        .order_by(Groupe.ordre_hemicycle.asc().nulls_last(), Groupe.sigle, Depute.nom, Depute.prenom)
    ).all()

    votes_par_groupe: dict[str, list] = {}
    groupes: dict[str, Groupe] = {}
    for vote, nom, prenom, groupe in lignes:
        votes_par_groupe.setdefault(groupe.id, []).append((vote, nom, prenom))
        groupes[groupe.id] = groupe

    tableau = []
    for groupe_id, votes in votes_par_groupe.items():
        groupe = groupes[groupe_id]
        compte = Counter(vote.position for vote, _, _ in votes)
        non_inscrits = groupe.sigle == SIGLE_NON_INSCRITS
        position = None if non_inscrits else position_du_groupe(compte)
        dissidents = [
            Dissident(depute_id=vote.depute_id, nom=nom, prenom=prenom, position=vote.position)
            for vote, nom, prenom in votes
            if position in VOTE_OPPOSE and vote.position == VOTE_OPPOSE[position]
        ]
        tableau.append(
            GroupeScrutin(
                id=groupe.id,
                sigle=groupe.sigle,
                nom=groupe.nom,
                couleur=groupe.couleur,
                ordre_hemicycle=groupe.ordre_hemicycle,
                position=position,
                pour=compte["pour"],
                contre=compte["contre"],
                abstentions=compte["abstention"],
                non_votants=compte["non_votant"],
                dissidents=dissidents,
            )
        )

    return DetailScrutin(
        id=scrutin.id,
        numero=scrutin.numero,
        date=scrutin.date,
        objet=scrutin.objet,
        type=scrutin.type,
        resultat=scrutin.resultat,
        pour=scrutin.pour,
        contre=scrutin.contre,
        abstentions=scrutin.abstentions,
        non_votants=scrutin.non_votants,
        seance_id=scrutin.seance_id,
        loi=en_loi(dossier.id, dossier.titre_court or dossier.titre_officiel) if dossier else None,
        groupes=tableau,
        votes=[
            VoteDepute(
                depute_id=vote.depute_id,
                nom=nom,
                prenom=prenom,
                groupe_id=vote.groupe_id,
                position=vote.position,
                par_delegation=vote.par_delegation,
            )
            for vote, nom, prenom, _ in lignes
        ],
    )
