# CLAUDE.md — Mot pour mot

Contexte du projet pour Claude Code. À lire avant toute tâche. Le cadrage complet est dans `docs/cadrage/` : en cas de doute, ces documents font foi, et ce fichier les résume.

## Le projet en bref

Appli web open source qui montre, loi par loi, ce que chaque groupe politique de l'Assemblée nationale en pense, avec des citations vérifiées mot pour mot, et qui permet de chercher « qui a dit quoi, quand » dans les débats.

- **Public** : citoyens curieux, militants, étudiants (personas : `docs/cadrage/01-personas.md`).
- **Contexte** : projet perso d'un data analyst (en alternance), aussi utilisé comme projet à présenter en entretien. Le code, les choix et la doc doivent donc être propres et explicables.
- **Langue** : tout en français (doc, commentaires, messages de commit, interface). Les noms dans le code (tables, variables, fonctions) sont en français sans accents, en snake_case : `intervention`, `numero_texte`.

## Décisions prises (ne pas remettre en cause sans demander)

| Sujet | Décision |
|---|---|
| Nom | « Mot pour mot », dépôt `mot-pour-mot` (1er nov. 2026) |
| Architecture | Appli avec serveur, tout tourne sur le PC Windows de l'auteur (ADR-001, ADR-005) |
| Base | PostgreSQL, plein texte en configuration française, puis pgvector en V1.1 (ADR-002) |
| Schéma | SQLAlchemy 2.0 + migrations Alembic, modèles partagés entre pipeline et API ; `texte` identifié par (legislature, numero) ; `cree_le` / `maj_le` sur les tables open data (1er nov. 2026) |
| API | FastAPI, lecture seule, préfixe `/api/v1` (ADR-003, spec : `08-specification-de-l-api.md`) |
| Front | React + Next.js, mobile d'abord (ADR-010) |
| Pipeline | Python ; c'est le seul composant qui écrit en base. Pas de run de nuit pour l'instant (le PC n'est pas allumé la nuit, 9 déc. 2026) : la collecte est lancée au début de chaque session de travail (voir « Façon de travailler »). Le run de nuit par le Planificateur de tâches reste la cible pour une machine allumée en permanence |
| IA | Qwen3 1,7B ou 4B, fine-tuné en QLoRA (Unsloth sous WSL2) sur une RTX 3060 12 Go, servi par Ollama ou llama.cpp, hors Docker (ADR-004) |
| Déploiement | Docker Compose pour la base, l'API et le front (ADR-009) ; Cloudflare Tunnel pour ouvrir aux amis (la box est une Livebox : aucun port ouvert) ; mise en ligne tardive, le local d'abord |
| Machines | Tout sur le PC jusqu'à la mise en ligne ; à terme, un serveur (base, API, front) et le PC à GPU (run de nuit : pipeline et modèle) qui écrit dans la base à distance (9 déc. 2026). Règles à suivre dès maintenant : section « Préparer la séparation en deux machines » |
| Domaine | **mpm-an.fr** (choisi le 9 déc. 2026, pas encore acheté). Comme il contient « an », le site affiche « Site indépendant, sans lien avec l'Assemblée nationale » (charte de neutralité) |
| Licence du code | AGPL-3.0 |
| Données | L'open data AN fait foi (Licence Ouverte 2.0). Tricoteuses complète (ODbL : une base dérivée publiée reste sous ODbL). Datan sert au contrôle. |
| Ordre des groupes | Toujours celui de l'hémicycle, de gauche à droite (`groupe.ordre_hemicycle`, tiré de `pipeline/reference/ordre_hemicycle.csv`) |
| Couleurs | Couleurs officielles de l'AN pour les groupes (`couleurAssociee` de l'open data, décidé le 1er nov. 2026, confirmé le 9 déc. : wireframes corrigés) ; le reste de l'interface en noir sur fond cassé. Les couleurs très claires ou très sombres devront rester lisibles (design system, jalon 4) |
| Commissions | Les comptes rendus de commission (HTML/PDF seulement) sont reportés en V1.1 ; la V1 ne couvre que la séance publique |

## Principes non négociables

1. **Aucune citation sans vérification** : un extrait n'est publié que s'il existe mot pour mot (après normalisation des espaces et de la ponctuation) dans l'intervention liée (ADR-008). La référence est le compte rendu officiel de l'AN, qui remet en forme l'oral : la page Méthode le précise.
2. **Neutralité** : l'appli ne juge jamais qui a raison et traite tous les groupes de la même façon (`11-charte-de-neutralite.md`).
3. **Les sorties IA sont versionnées** et jamais écrasées (ADR-007).
4. **Les identifiants AN sont conservés** comme clés (PA… pour un acteur, PO… pour un organe), ce qui rend la collecte idempotente.
5. **Rien n'est supprimé** : les corrections de l'open data mettent les lignes à jour.

## Préparer la séparation en deux machines (décidé le 9 déc. 2026)

Tout tourne aujourd'hui sur le PC, mais le code doit pouvoir être réparti plus tard entre un serveur (base, API, front) et le PC à GPU (pipeline, modèle) sans réécriture :

- **Aucune adresse en dur** : base, modèle et services se trouvent par la configuration (`.env` : `DATABASE_URL`, puis une variable pour l'adresse du modèle Ollama ou llama.cpp). Pas de `localhost` ni de chemin absolu dans le code.
- **Les deux blocs n'échangent que par la base** : l'API et le front ne lisent jamais le cache de téléchargement du pipeline (`donnees/`) ni ses fichiers.
- **Le pipeline écrit par paquets et reste idempotent** : avec une base distante, une coupure réseau se rattrape au run suivant.
- **La base n'est jamais ouverte sur le réseau** : ports liés à 127.0.0.1 ; l'écriture à distance passera par un lien chiffré (VPN ou tunnel SSH), jamais par un port ouvert sur la box.
- **Le modèle est appelé par HTTP**, derrière la couche d'abstraction prévue par l'ADR-004 : il peut changer de machine ou de version sans toucher au pipeline.

## Données : ce qui a été vérifié (29 oct. 2026)

Vérifié sur l'échantillon officiel `Assemblee-nationale/opendata_snippets` (XML « Syceron » des comptes rendus de séance) :

- Chaque séance est découpée en points et en paragraphes. Chaque paragraphe porte :
  - `ID_ACTEUR` (ex. `PA1874`), l'orateur ;
  - `ordre_absolu_seance`, son rang dans la séance ;
  - `code_grammaire` et `code_parole`, le type de prise de parole ou de débat ;
  - `valeur_ptsODJ`, le point de l'ordre du jour ;
  - **`bibard`**, le numéro du texte discuté, au format « (n° 3851) » à nettoyer ;
  - `art` et `adt`, l'article et l'amendement discutés.
- Les métadonnées contiennent `DateSeance` et `Legislature`, et les résultats de vote (`ResultatVote`) sont inclus.
- **La liaison séance ↔ loi passe par le numéro du texte** (`bibard` → table `texte` → `dossier`), pas par Tricoteuses.
- Le groupe d'un orateur à une date se retrouve dans le jeu « acteurs et organes » (mandats datés) : il est stocké dans `appartenance`.
- La fréquence de mise à jour des séances n'est pas documentée (export daté de plusieurs jours) ; Tricoteuses sert pour la fraîcheur.
- Vu en écrivant le parseur (1er nov. 2026) : les paragraphes d'un orateur sont regroupés dans un `inter_extraction` qui porte sa qualité ; une interruption est un paragraphe à part, rangé dans le bloc de l'orateur interrompu ; plus de la moitié des paragraphes n'ont pas de `bibard` et héritent le numéro du texte de leur `Point` parent.

Vu sur les archives réelles de la 17e (1er nov. 2026, détail dans `03-inventaire-des-sources.md`) : le format des comptes rendus diffère de l'échantillon (camelCase, espace de noms, vrais identifiants CRSANR… et RUANR…), avec les mêmes attributs ; les exports sont quotidiens et le serveur gère les requêtes conditionnelles (ETag). Dans l'export réel, le numéro du texte (`bibard`, parfois écrit seul : « 912 ») n'est porté que par quelques paragraphes : il est propagé à tout le point de l'ordre du jour (66 % des 318 564 interventions de la 17e ont alors un numéro, et 96 % de ces numéros existent dans `texte`). Les gros textes budgétaires n'ont aucun numéro dans le compte rendu : à rattacher par le titre du point. Des versions provisoires (avant JO) ont des `ordre_absolu_seance` en double : elles sont mises de côté jusqu'à leur correction.

Le schéma cible est dans `docs/cadrage/05-dictionnaire-de-donnees.md`. Les noms y sont provisoires et doivent être fixés au jalon 1.

## Structure du dépôt (cible)

```
pipeline/  collecte, découpage, liaison, run de nuit
ml/        dataset, entraînement, évaluation, prompts (ml/prompts/t1_position_groupe.v1.md…)
api/       FastAPI, schémas, tests
web/       front Next.js
db/        schéma et migrations
docs/      dossier de cadrage, ADR, méthode, bilans de jalon (docs/bilans/)
docker-compose.yml
```

## Où on en est

- Cadrage terminé et relu (19 documents dans `docs/cadrage/`). Wireframes mobiles validés (11 écrans, décrits dans `10-wireframes.md`). Les maquettes ordinateur sont obsolètes.
- **Jalon 1 (modèle de données) : fait.** Schéma SQLAlchemy et migrations Alembic (`db/`), Docker Compose (base, API `/api/v1/statut`, front Next.js en squelette), CI GitHub Actions, parseur validé sur l'échantillon Syceron.
- **Jalon 2 (collecte) : fait** (PR #6 à #14). `python -m pipeline.collecte` enchaîne, pour une législature (17e par défaut) : téléchargement avec cache (`pipeline/telechargement.py`), acteurs et organes (`acteurs_organes.py`), dossiers et textes (`dossiers.py`), comptes rendus (`comptes_rendus.py`), scrutins (`scrutins.py`), liaison (`liaison.py`) ; le run est enregistré dans `run_pipeline`. Chaque étape a aussi sa commande. Résultat sur la 17e : 648 séances, 318 564 interventions, 80,8 % rattachées à une loi, 97,8 % des interventions de députés avec un groupe, 9 459 scrutins et 1,4 million de votes ; run complet en 3 minutes environ.
  - Choix à connaître : groupe attribué seulement aux députés et rapporteurs (pas aux ministres ni au président de séance) ; budgets rattachés par titre exact ; résolutions hors périmètre en V1 ; comptes rendus provisoires aux rangs en double mis de côté ; ordre de l'hémicycle dans `pipeline/reference/ordre_hemicycle.csv` ; l'API se connecte avec un utilisateur du rôle `lecture_seule`.
  - Pistes notées pour plus tard : type `resolution` (2,3 % des interventions), alias de titres saisis à la main, rattachement des scrutins sans dossier (62 %) par la séance.
- **Jalon 3 (API et recherche) : fait** (PR #16 à #21, passage dans `main` par la PR #22 ; éléments 5 et 6 du backlog ; spec : `08-specification-de-l-api.md`). Découpé en 5 PR :
  1. Lois : pagination commune, `GET /lois` (q, statut, theme) et `GET /lois/{id}` (étapes, étape courante, scrutins). Fait (PR #16).
  2. Interventions : `GET /interventions` (q, loi, groupe, depute, du, au) avec extrait surligné, `GET /interventions/{id}` (séance, point, voisines). Fait (PR #18).
  3. Séances : `GET /seances/{id}` (points de l'ordre du jour), `/seances/{id}/interventions` (dans l'ordre de la séance, texte entier) et `/lois/{id}/seances` (frise, sans pagination). Fait (PR #19).
  4. Scrutins : `GET /scrutins/{id}` (tableau par groupe, dissidents, votes par député dans l'ordre de l'hémicycle). Fait (PR #20). Position de groupe et dissidents calculés depuis les votes, pas repris de `positionMajoritaire` (incohérent avec les décomptes dans 3 % des cas) : règle de la charte de neutralité (décidée le 8 déc. 2026) : un dissident vote pour quand son groupe vote contre, ou l'inverse ; abstention, non-vote et absence ne sont pas des dissidences.
  5. Référentiel : `/groupes` et `/groupes/{id}` (composition, président, membres), `/deputes` (q sans accents, groupe, en_mandat, legislature) et `/deputes/{id}` (mandats). Fait (PR #21). Composition lue dans les mandats datés à une date de référence (aujourd'hui, ou le dernier jour d'une législature terminée) ; président compté une fois ; groupes dissous gardés avec 0 membre. Sur la 17e : 574 députés en mandat dans 12 groupes actifs, 80 sortis.
  - Choix de la PR #16, à réutiliser : pagination *keyset* (`api/pagination.py` : curseur opaque qui encode les valeurs de tri du dernier résultat, clés toutes décroissantes terminées par l'id, liste renvoyée sous `resultats` avec `next_cursor`) ; recherche partagée (`api/recherche.py` : `websearch_to_tsquery`, pertinence `ts_rank` convertie en `double precision` car le `real` arrondi faisait sauter des lignes au curseur, surlignage `<mark>` sur du HTML échappé) ; le champ `fiche` de `GET /lois/{id}` attend le jalon 5. `paginer` renvoie les lignes entières (colonnes nommées, puis clés de tri).
  - Choix de la PR 2 (mesures en tête de `api/interventions.py`) : ne sélectionner que les colonnes affichées (charger les entités traînait les tsvector dans le tri : 1,3 s → 160 ms pour « amendement ») ; pertinence non normalisée par la longueur (sinon les interjections passent devant les discours) ; texte court rendu entier, texte long en deux fragments ; dates `du`/`au` au calendrier de Paris.
  - La base de travail contient aussi l'échantillon de la 14e chargé au jalon 1 (séances `ECH-L14-…`, 56 764 interventions), qui apparaît dans les résultats : 375 328 interventions en tout, dont 318 564 de la 17e. Gardé pour le développement (décision de l'auteur, 5 déc. 2026), **à retirer avant la mise en ligne (jalon 9)**.
  - Bilan : 13 routes, 137 tests ; recherche à 190 ms au pire (critère de la roadmap : 500 ms). Conteneur de l'API reconstruit le 9 déc. 2026.
- **Jalon 4 (première version utile, sans IA) : en cours** : écrans Chercher, fiche loi avec frise des débats, détail des séances, hémicycle d'un vote et Chiffres de base, sur cette API. Il faudra aussi la route `/chiffres/composition` et les en-têtes de cache de la spec.
- Questions encore ouvertes :
  - **Génération des fiches IA sans run de nuit**, à trancher au jalon 6 : à la demande pendant une session, ou sur le futur serveur.
  - **Taille du modèle** : Qwen3 1,7B ou 4B, tranchée au jalon 7 par l'évaluation, pas a priori.

## Façon de travailler attendue

- **Au début de chaque session de travail**, lancer la collecte (`uv run python -m pipeline.collecte`, quelques minutes) avant le reste, et signaler les nouvelles séances. Elle est idempotente : sans nouveauté, rien ne change.
- Avancer par petites étapes vérifiables, avec des tests (pytest) pour les parseurs, l'API et le schéma.
- Expliquer brièvement les choix techniques non évidents : l'auteur doit pouvoir les défendre en entretien.
- Si une demande contredit le cadrage, le signaler et demander avant de changer une décision.
- Mettre à jour `docs/cadrage/` (et ce fichier) quand une décision change.

## Workflow Git (décidé le 1er nov. 2026)

```
feature/xxx ──PR──▶ develop ──PR (fin de jalon)──▶ main
```

- Les branches de travail partent de `develop` et sont préfixées : `feature/`, `fix/`, `docs/`.
- **Toute modification passe par une PR** : push direct, force-push et suppression interdits sur `main` et `develop` (rulesets GitHub).
- **Claude ouvre les PR mais ne les merge jamais** : l'auteur relit et merge lui-même. Aucune approbation n'est exigée par GitHub, car les PR sont ouvertes avec le compte de l'auteur, qui ne peut pas approuver les siennes.
- Merge en *squash* vers `develop` (un commit par fonctionnalité), en *merge commit* vers `main`.
- `develop` → `main` à chaque fin de jalon. Quand la CI existera, les tests devront passer avant tout merge.

## Bilan de fin de jalon (demandé le 9 déc. 2026)

À chaque fin de jalon, écrire `docs/bilans/jalon-NN.md`, sur le modèle de `jalon-03.md`, dans la même PR que la fermeture du jalon ou juste avant la PR `develop` → `main`. Il contient :
- les chiffres clés ;
- la frise des sessions et des PR ;
- l'avancement des jalons ;
- ce que la réalité a changé par rapport au plan ;
- les choix techniques mesurés ;
- les décisions datées ;
- ce qui reste à faire.

Les bilans s'enchaînent pour qu'on puisse suivre l'évolution du projet : chacun couvre le jalon écoulé et renvoie au précédent.
