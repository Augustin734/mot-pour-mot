"""Routes des séances : détail d'une séance et ses interventions dans l'ordre.

La V1 ne couvre que la séance publique ; les réunions de commission viendront en V1.1.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel
from sqlalchemy import func, literal, select
from sqlalchemy.orm import Session

from api import recherche
from api.base import session
from api.interventions import GroupeCourt, LoiCourte, Orateur, en_groupe, en_loi, en_orateur, titre_loi
from api.pagination import Page, Pagination, pagination, paginer
from db.modeles import Dossier, Groupe, Intervention, PointOdj, Seance

routeur = APIRouter(prefix="/seances", tags=["Séances"])


class PointSeance(BaseModel):
    id: str
    numero: int | None  # rang dans l'ordre du jour
    titre: str
    loi: LoiCourte | None
    nb_interventions: int


class DetailSeance(BaseModel):
    id: str
    legislature: int
    type: str
    debut: datetime
    url_compte_rendu: str | None
    url_video: str | None
    nb_interventions: int
    points: list[PointSeance]  # dans l'ordre du jour


class InterventionSeance(BaseModel):
    id: int
    ordre: int
    point_id: str | None
    orateur: Orateur
    groupe: GroupeCourt | None
    texte: str  # texte brut, non échappé
    # Avec une recherche : texte entier, HTML échappé, mots trouvés entourés de <mark>.
    texte_surligne: str | None
    nb_mots: int | None


def seance_ou_404(db: Session, id: str) -> Seance:
    seance = db.get(Seance, id)
    if seance is None:
        raise HTTPException(404, f"Séance introuvable : {id}")
    return seance


@routeur.get("/{id}", summary="Une séance et les points de son ordre du jour")
def lire_seance(
    db: Annotated[Session, Depends(session)],
    id: Annotated[str, Path(description="Identifiant AN de la séance")],
) -> DetailSeance:
    seance = seance_ou_404(db, id)

    nb_par_point = (
        select(Intervention.point_id, func.count().label("nb"))
        .where(Intervention.seance_id == id)
        .group_by(Intervention.point_id)
        .subquery()
    )
    points = db.execute(
        select(PointOdj, Dossier.id.label("loi_id"), titre_loi().label("loi_titre"), nb_par_point.c.nb)
        .outerjoin(Dossier, PointOdj.dossier_id == Dossier.id)
        .outerjoin(nb_par_point, nb_par_point.c.point_id == PointOdj.id)
        .where(PointOdj.seance_id == id)
        .order_by(PointOdj.numero.asc().nulls_last(), PointOdj.id)
    ).all()
    nb_interventions = db.scalar(select(func.count()).where(Intervention.seance_id == id))

    return DetailSeance(
        id=seance.id,
        legislature=seance.legislature,
        type=seance.type,
        debut=seance.debut,
        url_compte_rendu=seance.url_compte_rendu,
        url_video=seance.url_video,
        nb_interventions=nb_interventions,
        points=[
            PointSeance(
                id=point.id,
                numero=point.numero,
                titre=point.titre,
                loi=en_loi(loi_id, loi_titre),
                nb_interventions=nb or 0,
            )
            for point, loi_id, loi_titre, nb in points
        ],
    )


@routeur.get("/{id}/interventions", summary="Les interventions d'une séance, dans l'ordre")
def lister_interventions_seance(
    db: Annotated[Session, Depends(session)],
    page: Annotated[Pagination, Depends(pagination)],
    id: Annotated[str, Path(description="Identifiant AN de la séance")],
    q: Annotated[str | None, Query(description="Mots cherchés (\"expression exacte\", -exclu)")] = None,
    groupe: Annotated[str | None, Query(description="Identifiant du groupe (PO…)")] = None,
    depute: Annotated[str | None, Query(description="Identifiant du député (PA…)")] = None,
) -> Page[InterventionSeance]:
    seance_ou_404(db, id)

    requete = (
        select(
            Intervention.id,
            Intervention.ordre,
            Intervention.point_id,
            Intervention.depute_id,
            Intervention.orateur_libelle,
            Intervention.qualite,
            Intervention.texte,
            Intervention.nb_mots,
            Groupe.id.label("groupe_id"),
            Groupe.sigle,
            Groupe.couleur,
        )
        .outerjoin(Groupe, Intervention.groupe_id == Groupe.id)
        .where(Intervention.seance_id == id)
    )
    if groupe is not None:
        requete = requete.where(Intervention.groupe_id == groupe)
    if depute is not None:
        requete = requete.where(Intervention.depute_id == depute)

    q = q.strip() if q else None
    if q:
        # La recherche filtre la séance sans changer l'ordre de lecture.
        tsquery = recherche.requete(q)
        requete = requete.add_columns(
            recherche.surligner(Intervention.texte, tsquery, "HighlightAll=true").label("texte_surligne")
        ).where(Intervention.recherche.op("@@")(tsquery))
    else:
        requete = requete.add_columns(literal(None).label("texte_surligne"))

    # ordre est unique dans une séance (contrainte de la table) : il suffit comme clé.
    lignes, suivant = paginer(db, requete, [Intervention.ordre], page, croissant=True)
    return Page(
        resultats=[
            InterventionSeance(
                id=ligne.id,
                ordre=ligne.ordre,
                point_id=ligne.point_id,
                orateur=en_orateur(ligne),
                groupe=en_groupe(ligne.groupe_id, ligne.sigle, ligne.couleur),
                texte=ligne.texte,
                texte_surligne=ligne.texte_surligne,
                nb_mots=ligne.nb_mots,
            )
            for ligne in lignes
        ],
        next_cursor=suivant,
    )
