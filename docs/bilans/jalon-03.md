# Bilan du jalon 3 : API et recherche

*Arrêté au 9 décembre 2026, à la fermeture du jalon (PR #22). Ce bilan couvre tout le projet, du cadrage à la fin du jalon 3, puisque c'est le premier.*

**En bref** : le socle de données est terminé. Toute la 17e législature est en base, rattachée aux lois et interrogeable par 13 routes en lecture seule. Le cadrage a tenu, puisque aucune décision d'architecture n'a bougé. Ce sont les données réelles qui ont forcé les ajustements.

| Chiffre clé | Valeur |
| --- | --- |
| Interventions de la 17e | 318 564 |
| Interventions rattachées à une loi | 80,8 % |
| Scrutins et votes nominatifs | 9 459 scrutins, 1,4 million de votes |
| Députés en mandat | 574, dans 12 groupes actifs |
| Routes d'API | 13 |
| Tests automatisés | 137 |
| Recherche, pire cas mesuré | 190 ms (critère de la roadmap : 500 ms) |
| Collecte complète de la 17e | environ 3 minutes |

## Frise du projet

Six semaines de calendrier, quatre sessions de travail.

| Date | Étape | PR |
| --- | --- | --- |
| 28 et 29 oct. 2026 | Fin du cadrage : 19 documents, 10 ADR, 11 wireframes. Données vérifiées sur l'échantillon officiel, commissions reportées en V1.1 | — |
| 1er nov. | Dépôt et workflow Git, puis jalons 1 et 2 dans la journée : schéma, migrations, CI, collecte complète de la 17e | #1 à #15 |
| 14 nov. | Début du jalon 3 : routes des lois, recherche plein texte, pagination par curseur | #16 |
| 5 au 9 déc. | Interventions, séances, scrutins avec dissidents, groupes et députés ; fermeture du jalon | #17 à #22 |

## Avancement des jalons

| Jalon | État |
| --- | --- |
| 1. Modèle de données | ✅ Fait : schéma, migrations Alembic, Docker Compose, CI |
| 2. Collecte | ✅ Fait : la 17e en 3 minutes, liée aux lois et aux groupes |
| 3. API et recherche | ✅ Fait : 13 routes, plein texte, dissidents |
| 4. Version sans IA | ⏳ En cours : Chercher, fiche loi, séances, hémicycle, Chiffres |
| 5. Un texte à la main | À faire |
| 6. Jeu de référence | À faire |
| 7. Modèle local | À faire |
| 8. Pipeline de nuit complet | À faire |
| 9. Mise en ligne pour les amis | À faire |
| 10. V1.1 | À faire |

Critère de passage de la phase « Socle données » (roadmap) : **atteint**. La majorité des débats est rattachée à leur loi (80,8 % des interventions), et la recherche répond en 190 ms au pire, pour une limite de 500 ms.

## Ce que les données réelles ont changé

Chaque écart a été mesuré sur les archives de l'AN avant d'être tranché.

| Sujet | Le cadrage prévoyait | Ce qu'on a trouvé | Ce qu'on a fait |
| --- | --- | --- | --- |
| Lien séance ↔ loi | Le numéro du texte dans chaque paragraphe | Il est rare dans l'export réel, et absent des budgets | Propagé à tout le point de l'ordre du jour ; budgets rattachés par leur titre |
| Format des comptes rendus | Celui de l'échantillon officiel | Un autre format (camelCase, espace de noms), et des versions provisoires aux rangs en double | Parseur adapté ; versions provisoires mises de côté jusqu'à leur correction |
| Position d'un groupe | Reprendre l'open data AN, qui fait foi | Son champ `positionMajoritaire` contredit les décomptes de l'AN pour 3 % des groupes, et vaut « pour » quand personne n'a voté | Position recalculée à partir des votes ; règle des dissidents écrite dans la charte |
| Présence en séance | Non traitée | L'AN ne publie aucune liste de présence, et 15 % des votes sont par délégation | Ne jamais déduire une absence d'un vote manquant (ajouté à la charte) |
| Périmètre | Séance publique et commissions | Les commissions n'existent qu'en HTML et PDF | Commissions reportées en V1.1 ; résolutions hors périmètre en V1 |

## Des choix techniques tranchés par la mesure

Chacun a été essayé sur la vraie base avant d'être retenu. Elle compte 375 000 interventions avec l'échantillon de la 14e.

| Choix | Avant | Après | Pourquoi |
| --- | --- | --- | --- |
| Ne sélectionner que les colonnes affichées | 1,3 s | 160 ms | Charger les entités entières traînait les index plein texte dans le tri (« amendement », 88 000 résultats) |
| Score de pertinence en `double precision` | 37 résultats sur 64 | 64 sur 64 | Le score arrondi en passant par Python faisait sauter des résultats d'une page à l'autre |
| Classement sans normalisation par la longueur | interjections de 4 mots en tête | discours de 300 mots et plus en tête | Normalisé, il faisait passer « Et les agriculteurs ! » devant les vrais discours |
| Extrait entier pour un texte court | « agriculteurs » | la phrase entière | Le mode fragments de PostgreSQL rognait aussi les textes courts |
| Pagination par curseur (*keyset*) | — | coût constant par page | Les pages restent stables quand le run de nuit ajoute des lignes |

## Décisions prises en route

| Date | Décision |
| --- | --- |
| 28 oct. | Ordre d'affichage des groupes : celui de l'hémicycle, de gauche à droite |
| 29 oct. | Comptes rendus de commission reportés en V1.1 |
| 1er nov. | Nom « Mot pour mot », couleurs officielles de l'AN, workflow Git par PR |
| 1er nov. | Groupe attribué aux seuls députés et rapporteurs ; résolutions hors V1 |
| 5 déc. | Échantillon de la 14e gardé pour le développement, à retirer avant la mise en ligne |
| 8 déc. | Un dissident vote à l'opposé de son groupe ; l'abstention, le non-vote et l'absence n'en sont pas |
| 9 déc. | Couleurs officielles de l'AN confirmées (wireframes corrigés) |
| 9 déc. | Cible à deux machines : un serveur (base, API, front) et le PC à GPU (run de nuit), avec des règles à suivre dès maintenant dans le code |
| 9 déc. | Accès public par Cloudflare Tunnel (la box est une Livebox) ; mise en ligne tardive, le local d'abord |
| 9 déc. | Taille du modèle (Qwen3 1,7B ou 4B) tranchée au jalon 7 par l'évaluation, pas a priori |

## Ce qui n'a pas bougé

Les dix ADR tiennent toujours :
- une appli avec serveur, hébergée sur le PC (ADR-001 et 005) ;
- PostgreSQL et sa recherche plein texte en français (ADR-002) ;
- FastAPI en lecture seule (ADR-003) ;
- un petit modèle local fine-tuné, des sorties IA versionnées et des citations vérifiées mot pour mot (ADR-004, 007 et 008) ;
- l'open data AN comme source de vérité (ADR-006), nuancé pour un champ dérivé ;
- Docker Compose et Next.js (ADR-009 et 010).

## Ce qui reste à faire

**Pour le jalon 4 :**
- les écrans Chercher, fiche loi et sa frise, séance, hémicycle d'un vote et Chiffres de base ;
- la route `/chiffres/composition` ;
- les en-têtes de cache demandés par la spec.

**Dettes notées au passage :**
- liens vers le compte rendu et la vidéo des séances, encore vides ;
- échantillon de la 14e à retirer de la base avant la mise en ligne ;
- type `resolution`, alias de titres, et 62 % de scrutins sans loi rattachée.

**Questions ouvertes :**
- **Nom de domaine** : `mot-pour-mot.fr` et `motpourmot.fr` sont déjà enregistrés. À trancher avant le jalon 9.

**Rythme** : la roadmap comptait 2 à 3 mois par phase, et la phase « Socle données » a pris environ 6 semaines de calendrier. Le jalon 4 est d'une autre nature (front, design, tests de parcours) : l'estimation est à revoir à sa fin, pas à extrapoler.

---

*Sources : historique Git et pull requests du dépôt, dossier `docs/cadrage/`, mesures faites sur la base locale. Un bilan est écrit à la fin de chaque jalon, dans `docs/bilans/`.*
