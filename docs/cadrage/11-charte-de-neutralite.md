# Charte de neutralité

L'appli rapporte ce que chaque groupe a dit, dans ses propres termes et sous la même forme pour tous ; elle ne juge jamais qui a raison. Cette charte s'applique aux résumés IA, aux textes rédigés à la main et aux indicateurs.

## Ce que l'appli fait, et ne fait pas

| L'appli fait | L'appli ne fait pas |
| --- | --- |
| Rapporte les arguments de chaque groupe | Dire si un argument est vrai ou faux |
| Cite les propos exacts avec leur source | Qualifier un groupe (« extrême », « radical », « modéré ») |
| Montre les votes et leurs résultats | Recommander un vote ou un parti |
| Explique les procédures | Noter ou classer les députés |
| Publie des indicateurs avec leurs limites | Présenter un indicateur comme une mesure de qualité du travail |

## Règles de résumé

1. **Fidélité** : un argument résumé doit pouvoir être reconnu par le groupe qui l'a porté.
2. **Attribution explicite** : chaque argument est introduit par son groupe (« selon le groupe X », « le groupe X estime que »).
3. **Pas d'adjectif évaluatif** de la part de l'appli : ni « juste », « dangereux », « irréaliste », sauf dans une citation.
4. **Vocabulaire du groupe** : on reprend ses mots (« aide à mourir » ou « suicide assisté » selon qui parle), sans les remplacer par ceux d'un autre.
5. **Noms officiels** : chaque groupe est désigné par son nom officiel à l'Assemblée.
6. **Pas de position déduite** : sans prise de parole, un groupe est affiché « ne s'est pas exprimé », même si son vote est connu (le vote s'affiche séparément).
7. **Divisions visibles** : un groupe divisé est affiché « divisé », avec les arguments des deux côtés.

## Règles de citation

- Une citation est **exacte mot pour mot** ; une coupure est marquée par « \[…\] ».
- **Mot pour mot, par rapport au compte rendu officiel** (précisé le 9 décembre 2026) : la référence est le compte rendu intégral de l'AN, pas la parole prononcée. Ce compte rendu, procès-verbal de la séance publié au Journal officiel, est rédigé à partir des notes des rédacteurs et de l'enregistrement : il *« doit respecter la pensée de l'orateur, mais nécessite une remise en forme pour éliminer les scories, imprécisions et maladresses de l'expression orale »*, et les orateurs peuvent y apporter *« des modifications purement formelles »* avant publication ([Fiche 50 de l'AN, « La séance plénière »](https://www.assemblee-nationale.fr/dyn/contenu/telechargement/629125/file/Fiche%2050%20-%20La%20s%C3%A9ance%20pl%C3%A9ni%C3%A8re.pdf)). La page Méthode le dit en clair et renvoie à la vidéo de la séance pour la parole brute.
- Une citation ne doit **pas inverser le sens** du propos (ironie, question rhétorique, citation d'un adversaire).
- Longueur : **40 mots maximum** ; le lien vers l'intervention complète est toujours affiché.
- Chaque argument a **au moins une citation** ; un argument sans citation vérifiée n'est pas publié.

## Traitement identique

- Même nombre maximum d'arguments par groupe (4), même format, même longueur cible.
- **Ordre d'affichage fixe** pour tous les textes, celui des sièges dans l'hémicycle, de la gauche vers la droite (décidé le 28 octobre 2026).
- Un audit automatique compare longueur, ton et vocabulaire des résumés par groupe (V1.1).

## Indicateurs

- Chaque indicateur affiche sa **définition**, sa **source** et ses **limites**.
- Aucun classement « meilleur / pire député ».
- La participation aux scrutins n'est jamais appelée « présence ».
- **Position d'un groupe et dissidents** (décidé le 8 décembre 2026) : calculés à partir des votes nominatifs, avec la même règle pour tous. La position du groupe est celle (pour, contre, abstention) qu'ont choisie le plus de ses membres ; en cas d'égalité en tête, le groupe est « divisé ». Un dissident est un membre qui a voté contre la position de son groupe : pour quand le groupe vote contre, contre quand il vote pour. S'abstenir, ne pas prendre part au vote ou être absent n'est pas une dissidence ; un groupe qui s'abstient ou qui est divisé n'a pas de dissidents. Les scrutins ne disent pas qui était présent : un député absent n'y figure pas, et il ne faut jamais déduire une absence d'un vote manquant. Les non-inscrits n'ont ni position commune ni dissidents. Le champ `positionMajoritaire` de l'open data n'est pas repris, car il contredit les décomptes de l'AN pour environ 3 % des groupes de la 17e.

## Indépendance

- L'appli n'est ni éditée ni validée par l'Assemblée nationale, et le dit (décidé le 9 décembre 2026) : la mention « Site indépendant, sans lien avec l'Assemblée nationale » figure en pied de page et sur la page Méthode. Elle compte d'autant plus que le domaine (mpm-an.fr) contient « an ».
- Les données viennent de l'open data de l'AN (Licence Ouverte 2.0), dont la source est citée sur chaque page qui les affiche.

## Corrections

- Tout signalement reçoit une réponse ; une erreur confirmée est corrigée dans les 7 jours.
- Les corrections sont visibles : la fiche indique qu'elle a été corrigée, et l'historique garde l'ancienne version.
- Une erreur récurrente devient un exemple d'entraînement (boucle d'amélioration, V2).

## Application

Cette charte est publiée sur la page Méthode, versionnée dans le dépôt, et reprise sous forme condensée dans chaque prompt (voir le guide de rédaction des prompts).
