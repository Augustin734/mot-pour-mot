"""Routes des interventions : recherche « qui a dit quoi, quand » et détail d'une prise de parole.

Mesures sur la base locale (375 000 interventions : la 17e et l'échantillon de la 14e,
décembre 2026) :
- un mot très fréquent (« amendement », 88 000 résultats) se classe par pertinence en
  moins de 200 ms ;
- la requête ne sélectionne que les colonnes affichées : charger les entités entières
  traînait les colonnes tsvector à travers les jointures et le tri (1,3 s pour ce mot) ;
- les extraits surlignés ne coûtent presque rien : PostgreSQL calcule ts_headline après
  le tri et le LIMIT, donc pour les seules lignes de la page ;
- la pertinence n'est pas normalisée par la longueur : normalisée, elle faisait passer
  les interjections de quelques mots (« Et les agriculteurs ! ») devant les discours
  qui traitent vraiment du sujet.
"""

import html
from datetime import date, datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel
from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import Session

from api import recherche
from api.base import session
from api.pagination import Page, Pagination, pagination, paginer
from db.modeles import Dossier, Groupe, Intervention, PointOdj, Seance

routeur = APIRouter(prefix="/interventions", tags=["Interventions"])

# Les dates du et au sont celles du calendrier parlementaire, à Paris.
FUSEAU = ZoneInfo("Europe/Paris")

# Extrait d'une intervention : un texte court est rendu en entier ; d'un texte long, on
# garde deux passages d'une trentaine de mots autour des mots cherchés (sans recherche,
# son début). Le mode fragments de ts_headline rognerait aussi les textes courts.
LONGUEUR_EXTRAIT = 300
OPTIONS_FRAGMENTS = 'MaxFragments=2, MaxWords=30, MinWords=12, FragmentDelimiter=" … "'

class Orateur(BaseModel):
    depute_id: str | None  # vide pour un ministre ou une personne extérieure
    libelle: str
    qualite: str


class GroupeCourt(BaseModel):
    id: str
    sigle: str
    couleur: str | None


class LoiCourte(BaseModel):
    id: str
    titre: str


class InterventionTrouvee(BaseModel):
    id: int
    seance_id: str
    date: datetime  # début de la séance
    ordre: int
    orateur: Orateur
    groupe: GroupeCourt | None
    loi: LoiCourte | None
    # HTML échappé ; avec une recherche, les mots trouvés sont entourés de <mark>.
    extrait: str
    nb_mots: int | None


class SeanceCourte(BaseModel):
    id: str
    debut: datetime
    url_compte_rendu: str | None
    url_video: str | None


class PointCourt(BaseModel):
    id: str
    titre: str


class DetailIntervention(BaseModel):
    id: int
    ordre: int
    orateur: Orateur
    groupe: GroupeCourt | None
    loi: LoiCourte | None
    seance: SeanceCourte
    point: PointCourt | None
    article: str | None
    amendement: str | None
    texte: str  # texte brut, non échappé
    nb_mots: int | None
    # Prises de parole voisines dans la séance, pour lire le contexte.
    precedente_id: int | None
    suivante_id: int | None


def debut_du_texte(texte: str) -> str:
    """Début du texte, coupé entre deux mots, HTML échappé."""
    if len(texte) > LONGUEUR_EXTRAIT:
        texte = texte[:LONGUEUR_EXTRAIT].rsplit(" ", 1)[0] + " …"
    return html.escape(texte, quote=False)


def en_orateur(source: object) -> Orateur:
    """Orateur d'une intervention, ou d'une ligne qui en a les colonnes."""
    return Orateur(depute_id=source.depute_id, libelle=source.orateur_libelle, qualite=source.qualite)


def en_groupe(id: str | None, sigle: str | None, couleur: str | None) -> GroupeCourt | None:
    return GroupeCourt(id=id, sigle=sigle, couleur=couleur) if id else None


def en_loi(id: str | None, titre: str | None) -> LoiCourte | None:
    return LoiCourte(id=id, titre=titre) if id else None


def titre_loi() -> ColumnElement[str]:
    return func.coalesce(Dossier.titre_court, Dossier.titre_officiel)


def debut_du_jour(jour: date) -> datetime:
    return datetime.combine(jour, time.min, FUSEAU)


@routeur.get("", summary="Recherche dans les interventions, avec extrait surligné")
def lister_interventions(
    db: Annotated[Session, Depends(session)],
    page: Annotated[Pagination, Depends(pagination)],
    q: Annotated[str | None, Query(description="Mots cherchés (\"expression exacte\", -exclu)")] = None,
    loi: Annotated[str | None, Query(description="Identifiant du dossier (DLR…)")] = None,
    groupe: Annotated[str | None, Query(description="Identifiant du groupe (PO…)")] = None,
    depute: Annotated[str | None, Query(description="Identifiant du député (PA…)")] = None,
    du: Annotated[date | None, Query(description="Séances à partir de ce jour (inclus)")] = None,
    au: Annotated[date | None, Query(description="Séances jusqu'à ce jour (inclus)")] = None,
) -> Page[InterventionTrouvee]:
    if du is not None and au is not None and du > au:
        raise HTTPException(422, "La date « du » doit précéder la date « au »")

    # Seulement les colonnes affichées (voir les mesures en tête du module).
    requete = (
        select(
            Intervention.id,
            Intervention.seance_id,
            Seance.debut,
            Intervention.ordre,
            Intervention.depute_id,
            Intervention.orateur_libelle,
            Intervention.qualite,
            Intervention.nb_mots,
            Groupe.id.label("groupe_id"),
            Groupe.sigle,
            Groupe.couleur,
            Dossier.id.label("loi_id"),
            titre_loi().label("loi_titre"),
        )
        .join(Seance, Intervention.seance_id == Seance.id)
        .outerjoin(Groupe, Intervention.groupe_id == Groupe.id)
        .outerjoin(Dossier, Intervention.dossier_id == Dossier.id)
    )
    if loi is not None:
        requete = requete.where(Intervention.dossier_id == loi)
    if groupe is not None:
        requete = requete.where(Intervention.groupe_id == groupe)
    if depute is not None:
        requete = requete.where(Intervention.depute_id == depute)
    if du is not None:
        requete = requete.where(Seance.debut >= debut_du_jour(du))
    if au is not None:
        requete = requete.where(Seance.debut < debut_du_jour(au + timedelta(days=1)))

    q = q.strip() if q else None
    if q:
        tsquery = recherche.requete(q)
        extrait = case(
            (
                func.length(Intervention.texte) <= LONGUEUR_EXTRAIT,
                recherche.surligner(Intervention.texte, tsquery, "HighlightAll=true"),
            ),
            else_=recherche.surligner(Intervention.texte, tsquery, OPTIONS_FRAGMENTS),
        )
        requete = requete.add_columns(extrait.label("extrait")).where(Intervention.recherche.op("@@")(tsquery))
        cles = [recherche.pertinence(Intervention.recherche, tsquery), Intervention.id]
    else:
        # Sans recherche : les plus récentes d'abord, dans l'ordre inverse de la séance.
        requete = requete.add_columns(Intervention.texte.label("extrait"))
        cles = [Seance.debut, Intervention.ordre, Intervention.id]

    lignes, suivant = paginer(db, requete, cles, page)
    resultats = [
        InterventionTrouvee(
            id=ligne.id,
            seance_id=ligne.seance_id,
            date=ligne.debut,
            ordre=ligne.ordre,
            orateur=en_orateur(ligne),
            groupe=en_groupe(ligne.groupe_id, ligne.sigle, ligne.couleur),
            loi=en_loi(ligne.loi_id, ligne.loi_titre),
            extrait=ligne.extrait if q else debut_du_texte(ligne.extrait),
            nb_mots=ligne.nb_mots,
        )
        for ligne in lignes
    ]
    return Page(resultats=resultats, next_cursor=suivant)


@routeur.get("/{id}", summary="Une intervention, avec sa séance et ses voisines")
def lire_intervention(
    db: Annotated[Session, Depends(session)],
    id: Annotated[int, Path(description="Identifiant de l'intervention")],
) -> DetailIntervention:
    intervention = db.get(Intervention, id)
    if intervention is None:
        raise HTTPException(404, f"Intervention introuvable : {id}")

    seance = db.get(Seance, intervention.seance_id)
    point = db.get(PointOdj, intervention.point_id) if intervention.point_id else None
    groupe = db.get(Groupe, intervention.groupe_id) if intervention.groupe_id else None
    dossier = db.get(Dossier, intervention.dossier_id) if intervention.dossier_id else None

    meme_seance = select(Intervention.id).where(Intervention.seance_id == intervention.seance_id)
    precedente = db.scalar(
        meme_seance.where(Intervention.ordre < intervention.ordre).order_by(Intervention.ordre.desc()).limit(1)
    )
    suivante = db.scalar(
        meme_seance.where(Intervention.ordre > intervention.ordre).order_by(Intervention.ordre).limit(1)
    )

    return DetailIntervention(
        id=intervention.id,
        ordre=intervention.ordre,
        orateur=en_orateur(intervention),
        groupe=en_groupe(groupe.id, groupe.sigle, groupe.couleur) if groupe else None,
        loi=en_loi(dossier.id, dossier.titre_court or dossier.titre_officiel) if dossier else None,
        seance=SeanceCourte.model_validate(seance, from_attributes=True),
        point=PointCourt.model_validate(point, from_attributes=True) if point else None,
        article=intervention.article,
        amendement=intervention.amendement,
        texte=intervention.texte,
        nb_mots=intervention.nb_mots,
        precedente_id=precedente,
        suivante_id=suivante,
    )
