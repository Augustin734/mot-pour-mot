# Wireframes

Les wireframes sont validés depuis le 28 octobre 2026 : 11 écrans téléphone, qui font référence, et 4 écrans ordinateur, sur le canevas [Maquettes – Mot pour mot](https://claude.ai/artifact/SR9vfzaSM5DRnnNNLDwHYA). Les lois, positions et propos affichés sont fictifs.

## Les 11 écrans téléphone

| # | Écran | Ce qu'on y fait | Comment on y arrive |
| --- | --- | --- | --- |
| 1 | Actu | Textes de la semaine en cartes : statut, titre, résumé d'une phrase, décompte des positions | Onglet Actu |
| 2 | Fiche loi – Résumé | Barre d'avancement, « En 30 secondes », ce qui fait débat, prochaine étape | Une carte Actu, un résultat de recherche |
| 3 | Fiche loi – Positions | Groupes rangés en Pour, Contre, Divisé, Pas encore exprimés | Onglet Positions de la fiche |
| 4 | Arguments d'un groupe | 2 à 4 arguments, chacun avec sa citation et un lien vers la séance | Toucher un groupe |
| 5 | Séance | Interventions en fil de conversation, filtres par groupe, recherche dans la séance | Frise des débats, une citation, un résultat de recherche |
| 6 | Chercher | Lois puis propos, mot cherché surligné, filtre Tout, Lois ou Propos | Onglet Chercher |
| 7 | Fiche loi – Débats | Frise des réunions, de la plus récente à la plus ancienne, vote à venir | Onglet Débats de la fiche |
| 8 | Résultat d'un vote | Hémicycle aux couleurs des groupes (point plein : pour, vide : contre), dissidents, tableau par groupe | Frise des débats, carte d'une loi adoptée |
| 9 | Comprendre | Recherche dans le glossaire, 5 guides, termes clés | Onglet Comprendre |
| 10 | Un guide | Étapes numérotées, un exemple réel à suivre, guide suivant | Liste des guides, terme technique d'une fiche |
| 11 | Chiffres (V1 de base) | Composition de l'Assemblée, participation aux scrutins avec son explication | Onglet Chiffres |

## Règles de navigation

- **Barre du bas, 4 onglets** : Actu · Chercher · Chiffres · Comprendre. Comprendre est à droite parce que c'est une aide qu'on consulte au besoin.
- **Fiche loi en 3 onglets** : Résumé · Positions · Débats.
- **Retour** toujours en haut à gauche, nommé d'après l'écran précédent.
- **Cartes blanches sur fond cassé** pour séparer les blocs, filets noirs réservés à l'en-tête et à la barre du bas.
- **Ordinateur** : les mêmes écrans, élargis en deux colonnes (contenu à gauche, contexte à droite).

## Décisions de direction artistique

- **Couleurs** : couleurs officielles de l'AN pour les groupes (`couleurAssociee` de l'open data, décidé le 1er novembre 2026 et confirmé le 9 décembre) ; le reste de l'interface en noir sur fond cassé, pour que seuls les groupes portent de la couleur. Certaines sont très claires (HOR `#B5E2F9`, LIOT `#FFD96F`, SOC `#F5B4CE`) ou très sombres (RN `#313567`, GDR `#830E21`) : le design system (jalon 4) devra les garder lisibles sur fond cassé comme en mode sombre, par exemple avec un contour sur les points de l'hémicycle et le sigle à côté de la couleur.
- **Pas de barres empilées** : les cartes Actu donnent un décompte en toutes lettres (« 5 groupes pour · 3 contre · 1 divisé »).
- **Version ordinateur en deux colonnes** : contenu principal à gauche, colonne de contexte à droite (agenda, chiffres, frise, filtres), séparées par un filet.
- **Typographie** : tout en Inter, titres gras en casse normale ; sur téléphone, texte courant en 16 px, infos secondaires en 14 px, titres de 22 à 26 px, zones cliquables d'au moins 44 px ; la police condensée est réservée au logo ; filets noirs de 1 px, boutons noirs à flèche.

Les anciens wireframes basse fidélité restent dans l'historique de ce document.
