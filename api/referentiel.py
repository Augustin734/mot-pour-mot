"""Routes du référentiel : groupes politiques et députés, pour les filtres et l'hémicycle.

La composition d'un groupe est lue dans les mandats datés (table appartenance), à une
date de référence : aujourd'hui pour la législature en cours, sinon son dernier jour.
Un président de groupe a deux mandats qui se chevauchent (membre et président) : il n'est
compté qu'une fois, et le mandat de président sert seulement à le désigner.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel
from sqlalchemy import ColumnElement, Subquery, and_, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from api.base import session
from api.interventions import GroupeCourt, en_groupe
from api.pagination import Page, Pagination, pagination, paginer
from db.modeles import Appartenance, Depute, Groupe, Legislature

routeur_groupes = APIRouter(prefix="/groupes", tags=["Référentiel"])
routeur_deputes = APIRouter(prefix="/deputes", tags=["Référentiel"])


class DeputeCourt(BaseModel):
    id: str
    nom: str
    prenom: str


class GroupeDetaille(BaseModel):
    id: str
    legislature: int
    sigle: str
    nom: str
    couleur: str | None
    ordre_hemicycle: int | None
    nb_membres: int  # membres et apparentés à la date de référence
    nb_apparentes: int
    president: DeputeCourt | None


class Membre(BaseModel):
    id: str
    nom: str
    prenom: str
    circonscription: str | None
    qualite: str  # membre, apparente ou non_inscrit
    depuis: date


class FicheGroupe(GroupeDetaille):
    date_reference: date
    membres: list[Membre]  # par nom


class DeputeListe(BaseModel):
    id: str
    nom: str
    prenom: str
    circonscription: str | None
    groupe: GroupeCourt | None  # groupe à la date de référence, sinon le dernier
    en_mandat: bool


class Mandat(BaseModel):
    groupe: GroupeCourt
    qualite: str
    debut: date
    fin: date | None


class FicheDepute(DeputeListe):
    mandats: list[Mandat]  # du plus récent au plus ancien


def legislature_ou_404(db: Session, numero: int | None) -> Legislature:
    """La législature demandée, ou la plus récente."""
    if numero is None:
        numero = db.scalar(select(func.max(Legislature.numero)))
    legislature = db.get(Legislature, numero) if numero is not None else None
    if legislature is None:
        raise HTTPException(404, f"Législature inconnue : {numero}")
    return legislature


def date_reference(legislature: Legislature) -> date:
    return legislature.fin or date.today()


def en_cours(le: date) -> ColumnElement[bool]:
    """Mandat de groupe en cours à cette date."""
    return and_(Appartenance.debut <= le, or_(Appartenance.fin.is_(None), Appartenance.fin >= le))


def mandats_de_groupe(legislature: int, le: date) -> Subquery:
    """Dernier mandat de groupe de chaque député (hors présidence) commencé avant la date.

    DISTINCT ON garde une ligne par député : la plus récente, et à début égal celle qui
    n'est pas terminée.
    """
    return (
        select(
            Appartenance.depute_id,
            Appartenance.groupe_id,
            Appartenance.qualite,
            Appartenance.debut,
            (or_(Appartenance.fin.is_(None), Appartenance.fin >= le)).label("en_mandat"),
        )
        .join(Groupe, Appartenance.groupe_id == Groupe.id)
        .where(Groupe.legislature == legislature, Appartenance.qualite != "president", Appartenance.debut <= le)
        .ext(distinct_on(Appartenance.depute_id))
        .order_by(Appartenance.depute_id, Appartenance.debut.desc(), Appartenance.fin.desc().nulls_first())
        .subquery()
    )


def compositions(db: Session, legislature: int, le: date) -> dict[str, tuple[int, int]]:
    """Nombre de membres et d'apparentés de chaque groupe à la date."""
    mandats = mandats_de_groupe(legislature, le)
    lignes = db.execute(
        select(
            mandats.c.groupe_id,
            func.count(),
            func.count().filter(mandats.c.qualite == "apparente"),
        )
        .where(mandats.c.en_mandat)
        .group_by(mandats.c.groupe_id)
    ).all()
    return {groupe_id: (nb, nb_apparentes) for groupe_id, nb, nb_apparentes in lignes}


def presidents(db: Session, legislature: int, le: date) -> dict[str, DeputeCourt]:
    lignes = db.execute(
        select(Appartenance.groupe_id, Depute.id, Depute.nom, Depute.prenom)
        .join(Depute, Appartenance.depute_id == Depute.id)
        .join(Groupe, Appartenance.groupe_id == Groupe.id)
        .where(Groupe.legislature == legislature, Appartenance.qualite == "president", en_cours(le))
    ).all()
    return {groupe_id: DeputeCourt(id=id, nom=nom, prenom=prenom) for groupe_id, id, nom, prenom in lignes}


def en_groupe_detaille(groupe: Groupe, composition: tuple[int, int], president: DeputeCourt | None) -> dict:
    return {
        "id": groupe.id,
        "legislature": groupe.legislature,
        "sigle": groupe.sigle,
        "nom": groupe.nom,
        "couleur": groupe.couleur,
        "ordre_hemicycle": groupe.ordre_hemicycle,
        "nb_membres": composition[0],
        "nb_apparentes": composition[1],
        "president": president,
    }


@routeur_groupes.get("", summary="Groupes d'une législature et leur composition")
def lister_groupes(
    db: Annotated[Session, Depends(session)],
    legislature: Annotated[int | None, Query(description="Numéro de la législature (la plus récente par défaut)")] = None,
) -> list[GroupeDetaille]:
    """Tous les groupes de la législature, de gauche à droite, y compris ceux qui n'ont plus
    de membres (dissous ou renommés : nb_membres vaut alors 0)."""
    leg = legislature_ou_404(db, legislature)
    le = date_reference(leg)
    nombres = compositions(db, leg.numero, le)
    chefs = presidents(db, leg.numero, le)
    groupes = db.scalars(
        select(Groupe)
        .where(Groupe.legislature == leg.numero)
        .order_by(Groupe.ordre_hemicycle.asc().nulls_last(), Groupe.sigle)
    ).all()
    return [
        GroupeDetaille(**en_groupe_detaille(g, nombres.get(g.id, (0, 0)), chefs.get(g.id))) for g in groupes
    ]


@routeur_groupes.get("/{id}", summary="Un groupe et ses membres")
def lire_groupe(
    db: Annotated[Session, Depends(session)],
    id: Annotated[str, Path(description="Identifiant AN du groupe (PO…)")],
) -> FicheGroupe:
    groupe = db.get(Groupe, id)
    if groupe is None:
        raise HTTPException(404, f"Groupe introuvable : {id}")
    le = date_reference(db.get(Legislature, groupe.legislature))
    mandats = mandats_de_groupe(groupe.legislature, le)
    membres = db.execute(
        select(Depute, mandats.c.qualite, mandats.c.debut)
        .join(mandats, mandats.c.depute_id == Depute.id)
        .where(mandats.c.groupe_id == id, mandats.c.en_mandat)
        .order_by(Depute.nom, Depute.prenom, Depute.id)
    ).all()
    nb_apparentes = sum(qualite == "apparente" for _, qualite, _ in membres)
    return FicheGroupe(
        **en_groupe_detaille(
            groupe, (len(membres), nb_apparentes), presidents(db, groupe.legislature, le).get(id)
        ),
        date_reference=le,
        membres=[
            Membre(
                id=depute.id,
                nom=depute.nom,
                prenom=depute.prenom,
                circonscription=depute.circonscription,
                qualite=qualite,
                depuis=debut,
            )
            for depute, qualite, debut in membres
        ],
    )


def motif_like(q: str) -> str:
    """Motif ILIKE « contient », les jokers % et _ saisis étant pris à la lettre."""
    echappe = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{echappe}%"


@routeur_deputes.get("", summary="Députés d'une législature, avec recherche par nom")
def lister_deputes(
    db: Annotated[Session, Depends(session)],
    page: Annotated[Pagination, Depends(pagination)],
    q: Annotated[str | None, Query(description="Nom ou prénom, accents et casse ignorés")] = None,
    groupe: Annotated[str | None, Query(description="Identifiant du groupe actuel (PO…)")] = None,
    en_mandat: Annotated[bool | None, Query(description="Seulement les députés en mandat (ou sortis)")] = None,
    legislature: Annotated[int | None, Query(description="Numéro de la législature (la plus récente par défaut)")] = None,
) -> Page[DeputeListe]:
    leg = legislature_ou_404(db, legislature)
    mandats = mandats_de_groupe(leg.numero, date_reference(leg))
    requete = (
        select(
            Depute.id,
            Depute.nom,
            Depute.prenom,
            Depute.circonscription,
            mandats.c.en_mandat,
            Groupe.id.label("groupe_id"),
            Groupe.sigle,
            Groupe.couleur,
        )
        .join(mandats, mandats.c.depute_id == Depute.id)
        .join(Groupe, mandats.c.groupe_id == Groupe.id)
    )
    q = q.strip() if q else None
    if q:
        motif = func.unaccent(motif_like(q))
        requete = requete.where(
            or_(
                func.unaccent(Depute.prenom + " " + Depute.nom).ilike(motif),
                func.unaccent(Depute.nom + " " + Depute.prenom).ilike(motif),
            )
        )
    if groupe is not None:
        requete = requete.where(mandats.c.groupe_id == groupe)
    if en_mandat is not None:
        requete = requete.where(mandats.c.en_mandat == en_mandat)

    lignes, suivant = paginer(db, requete, [Depute.nom, Depute.prenom, Depute.id], page, croissant=True)
    return Page(
        resultats=[
            DeputeListe(
                id=ligne.id,
                nom=ligne.nom,
                prenom=ligne.prenom,
                circonscription=ligne.circonscription,
                groupe=en_groupe(ligne.groupe_id, ligne.sigle, ligne.couleur),
                en_mandat=ligne.en_mandat,
            )
            for ligne in lignes
        ],
        next_cursor=suivant,
    )


@routeur_deputes.get("/{id}", summary="Un député et ses mandats de groupe")
def lire_depute(
    db: Annotated[Session, Depends(session)],
    id: Annotated[str, Path(description="Identifiant AN du député (PA…)")],
) -> FicheDepute:
    depute = db.get(Depute, id)
    if depute is None:
        raise HTTPException(404, f"Député introuvable : {id}")
    mandats = db.execute(
        select(Appartenance, Groupe)
        .join(Groupe, Appartenance.groupe_id == Groupe.id)
        .where(Appartenance.depute_id == id)
        .order_by(Appartenance.debut.desc(), Appartenance.fin.desc().nulls_first())
    ).all()

    aujourd_hui = date.today()
    de_groupe = [(a, g) for a, g in mandats if a.qualite != "president"]
    en_cours_ = [(a, g) for a, g in de_groupe if a.debut <= aujourd_hui and (a.fin is None or a.fin >= aujourd_hui)]
    actuel = (en_cours_ or de_groupe or [(None, None)])[0][1]
    return FicheDepute(
        id=depute.id,
        nom=depute.nom,
        prenom=depute.prenom,
        circonscription=depute.circonscription,
        groupe=en_groupe(actuel.id, actuel.sigle, actuel.couleur) if actuel else None,
        en_mandat=bool(en_cours_),
        mandats=[
            Mandat(
                groupe=en_groupe(g.id, g.sigle, g.couleur),
                qualite=a.qualite,
                debut=a.debut,
                fin=a.fin,
            )
            for a, g in mandats
        ],
    )
