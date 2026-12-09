# Spécification de l'API

Une API REST en lecture seule, préfixée `/api/v1`, qui sert tous les écrans du front ; la spécification OpenAPI détaillée sera générée par FastAPI.

## Conventions

- **Format** : JSON, dates ISO 8601, identifiants AN conservés.
- **Pagination** : `limit` (20 par défaut, 100 maximum) et `cursor` ; la réponse contient `resultats` et `next_cursor` (vide sur la dernière page). Le curseur est opaque : il encode les valeurs de tri du dernier résultat (pagination *keyset*), ce qui garde des pages stables quand le run de nuit ajoute des lignes.
- **Recherche** : `q` suit la syntaxe d'un moteur de recherche (`"expression exacte"`, `-mot` pour exclure, `or`), en configuration française (pluriels et accents ignorés). Avec `q`, les résultats sont triés par pertinence ; le texte surligné a son HTML échappé et entoure les mots trouvés de `<mark>…</mark>`. Sans `q`, les interventions vont de la plus récente à la plus ancienne ; leur `extrait` est le texte entier s'il est court (300 caractères au plus), sinon deux passages autour des mots trouvés (ou le début du texte, sans `q`). Les dates `du` et `au` sont incluses et lues à l'heure de Paris. Les interventions d'une séance (`/seances/{id}/interventions`) restent dans l'ordre de la séance, même avec `q`, et donnent le texte entier. La frise `/lois/{id}/seances` n'est pas paginée (45 séances au plus pour une loi de la 17e). `/scrutins/{id}` donne le tableau par groupe (position et dissidents selon la règle de la charte de neutralité) et tous les votes nominatifs, dans l'ordre de l'hémicycle puis par nom. La composition des groupes (`/groupes`, `/groupes/{id}`, groupe d'un député) est lue dans les mandats datés à une date de référence : aujourd'hui pour la législature en cours, sinon son dernier jour ; sans `legislature`, c'est la plus récente. Un président de groupe n'est compté qu'une fois. `/groupes` n'est pas paginé et garde les groupes dissous (0 membre). `/deputes` cherche dans le nom et le prénom sans tenir compte des accents ni de la casse.
- **Erreurs** : `{"error": {"code": "not_found", "message": "…"}}` avec le code HTTP correspondant.
- **Lecture seule** : uniquement des GET ; aucune authentification en V1.
- **Cache** : en-têtes de cache d'une heure, invalidés après le run de nuit.

## Endpoints V1

| Écran | Endpoint | Paramètres | Renvoie |
| --- | --- | --- | --- |
| Actu | `GET /actu` | statut, cursor | Cartes de lois triées par importance et date |
| Actu | `GET /agenda` | semaine | Textes à l'ordre du jour |
| Chercher | `GET /lois` | q, statut, theme, cursor | Lois correspondantes |
| Chercher | `GET /interventions` | q, loi, groupe, depute, du, au, cursor | Interventions avec extrait surligné |
| Fiche loi | `GET /lois/{id}` | — | Loi, étapes, dernière fiche IA, scrutins |
| Fiche loi | `GET /lois/{id}/fiches` | version | Historique des fiches IA |
| Fiche loi | `GET /lois/{id}/seances` | — | Frise des débats (séances publiques ; réunions de commission en V1.1) |
| Séance | `GET /seances/{id}` | — | Séance, points de l'ordre du jour |
| Séance | `GET /seances/{id}/interventions` | q, groupe, depute, cursor | Interventions dans l'ordre |
| Séance | `GET /interventions/{id}` | — | Une intervention et son contexte |
| Vote | `GET /scrutins/{id}` | — | Résultat, votes par député, dissidents, données d'hémicycle |
| Chiffres | `GET /chiffres/composition` | legislature | Composition de l'hémicycle et participation aux scrutins par groupe |
| Référentiel | `GET /groupes`, `GET /groupes/{id}` | legislature | Groupes et composition |
| Référentiel | `GET /deputes`, `GET /deputes/{id}` | q, groupe, en_mandat, legislature, cursor | Députés |
| Comprendre l'AN | `GET /guides`, `GET /guides/{slug}` | — | Guides |
| Comprendre l'AN | `GET /glossaire` | — | Termes et définitions |
| Transparence | `GET /methode` | — | Résultats d'évaluation, version du modèle |
| Transparence | `GET /statut` | — | Dernier run de nuit, fraîcheur des données |

## Endpoints V1.1

| Endpoint | Renvoie |
| --- | --- |
| `GET /chiffres/groupes` | Cohésion, amendements, temps de parole par groupe et période |
| `GET /chiffres/proximite` | Matrice de proximité de vote entre groupes |
| `GET /interventions?mode=semantique` | Recherche sémantique |
| `GET /lois/{id}/amendements` | Amendements clés par groupe |

## Exemple : `GET /lois/{id}`

```json
{
  "id": "DLR5L17N12345",
  "titre_court": "Loi sur l'aide à mourir",
  "statut": "en_cours",
  "etape_courante": {"type": "seance", "chambre": "AN", "date": "2026-10-14"},
  "fiche": {
    "version": 3,
    "genere_le": "2026-10-15T03:12:00Z",
    "modele": "qwen3-4b-ft-v2",
    "synthese": "…",
    "positions": [
      {
        "groupe": {"id": "PO800000", "sigle": "XYZ"},
        "position": "contre",
        "arguments": [
          {
            "texte": "…",
            "citation": {"extrait": "…", "intervention_id": 4821, "verifiee": true, "confiance": 0.95}
          }
        ]
      }
    ]
  },
  "scrutins": [{"id": "VTANR5L17V1234", "resultat": "adopte", "pour": 305, "contre": 199}]
}
```

Les identifiants et valeurs de cet exemple sont fictifs.
