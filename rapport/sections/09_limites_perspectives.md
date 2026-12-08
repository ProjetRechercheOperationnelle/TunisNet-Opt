# 9. Limites et perspectives

*Rédaction : tout le groupe. Chaque chapitre de module détaille ses propres limites ; ce chapitre les regroupe par nature et classe les perspectives par intérêt.*

TunisNet-Opt montre qu'une chaîne de 7 modèles reliés par une base commune peut planifier un réseau mobile de bout en bout. Elle va de l'implantation des antennes à la tournée de maintenance, et chaque modèle se résout en moins d'une seconde. Ce résultat repose sur quatre familles de simplifications : les données, la modélisation de chaque module, l'enchaînement des modules et l'application. Ce chapitre les assume et indique comment les lever.

## 9.1 Les données

Les données sont **synthétiques** (chapitre 4). Aucun opérateur ne publie ses antennes ni sa charge réseau.
- La géographie et la population sont réelles, mais les coordonnées sont des centres de délégations, et la demande est uniforme dans chaque zone.
- Les coûts et les paramètres radio sont des ordres de grandeur, pas des tarifs d'opérateur.
- Chaque site dessert sa propre délégation. Une coupure d'électricité sur une délégation ne touche donc qu'un seul site (scénario D3).

**Conséquence.** Les résultats servent à **comparer des décisions entre scénarios**, pas à dimensionner un réseau réel. Les conclusions qualitatives restent valables, car elles tiennent à la structure du problème et non aux valeurs exactes :
- le budget de M1 fixe la taille de toute la chaîne ;
- la radio sature avant la fibre ;
- les batteries ne se rentabilisent que sur les sites exposés aux coupures.

**Perspective.** Il faudrait remplacer le générateur par des données d'opérateur (positions des sites, comptages de trafic par cellule, tarifs), ou au minimum par des données ouvertes plus fines : population par secteur, cartes de couverture publiées par le régulateur. Le chargeur (`core/loader.py`) vérifie déjà les colonnes et les valeurs, donc changer de source ne demande pas de toucher aux modèles.

## 9.2 La modélisation de chaque module

| Module | Simplification principale | Perspective |
|---|---|---|
| M1 | Une zone est rattachée à un seul site ; la portée est un disque fixe, sans relief. | Rattachement fractionnaire (les abonnés d'une zone partagés entre cellules) ; portée calculée avec un modèle de propagation. |
| M2 | Interférences par paires et par seuils de distance, sans cumul ; canaux de même largeur. | Brouillage cumulé (rapport signal sur interférence) ; canaux de largeurs différentes ; autoriser moins de canaux que demandé, avec une pénalité. |
| M3 | Capacité continue, alors qu'elle s'achète par paliers (1, 10, 100 Gbps). | Variables entières de modules de capacité ; inégalités valides pour renforcer la borne PL (écart d'intégralité de 84,5 %). |
| M4 | Une seule coupure de fibre à la fois ; les nœuds ne tombent jamais. | Coupures doubles (même tranchée) et pannes de nœuds, en ne gardant que les coupures les plus probables. |
| M5 | Latence garantie en moyenne par station, et non chemin par chemin ; latence fixe, sans file d'attente. | Choix d'un chemin par station (PLNE) pour une garantie stricte ; latence croissante avec la charge, approchée par morceaux. |
| M6 | Une journée type de 6 créneaux de 4 h ; vieillissement de la batterie ignoré. | Créneaux d'une heure ; plusieurs journées (semaine, saisons) ; coût de cyclage de la batterie. |
| M7 | Un technicien, une journée, sans fenêtre horaire ; formulation MTZ. | Plusieurs techniciens sur plusieurs jours (tournées de véhicules avec fenêtres horaires) ; sous-tours éliminés à la volée pour les grandes instances. |

Plusieurs de ces perspectives transformeraient un PL en PLNE : un chemin unique dans M5, des paliers de capacité dans M3. Elles feraient donc **perdre les valeurs duales**, qui sont l'un des apports du projet (chapitre 6). C'est un arbitrage assumé : M5 et M6 restent des PL pour pouvoir dire **quelle ressource renforcer et combien elle rapporte**.

## 9.3 L'enchaînement des modules

C'est la limite la plus structurante. La chaîne est **séquentielle** : chaque module prend les décisions du précédent comme des données fixes. La solution d'ensemble n'est donc pas un optimum global. Trois boucles de retour seraient utiles, mais ne sont pas automatisées :

| Boucle manquante | Ce qui peut arriver aujourd'hui | Piste |
|---|---|---|
| M2 → M1 | M1 ouvre deux sites trop proches, et M2 paie une forte pénalité d'interférence. | Relancer M1 en interdisant les paires incompatibles (coupes générées par M2). |
| M3 → M1 | M1 ouvre une station isolée, très chère à raccorder en fibre. | Ajouter à M1 une estimation du coût de raccordement, ou résoudre M1 et M3 ensemble. |
| M4 ↔ M3 | M3 construit un réseau presque en arbre, que M4 doit ensuite protéger à grands frais (1,76 M DT sur S0). | Conception conjointe réseau + secours : un réseau un peu plus cher, mais en anneau, serait bien moins coûteux à protéger. |
| M6 → M5 | Une station sans électricité continue de recevoir du trafic dans M5. | Réduire la capacité radio des sites où M6 coupe l'alimentation. |

La seule boucle implémentée, **M5 → M3**, a montré ses deux faces (chapitre 6) :
- elle donne la **bonne direction** : dans l'expérience R1, elle réorganise le backbone autour du lien saturé, pour 69 350 DT ;
- elle **surestime le gain** (12 000 DT par jour estimés, 917 DT par jour mesurés), car une duale n'est qu'une valeur marginale, valable sur une plage étroite.

**Perspectives.**
- Plafonner la capacité valorisée à la plage de validité de la duale.
- À plus long terme, remplacer la rétroaction par une **décomposition de Benders** : M3 comme problème maître, M5 comme sous-problème, dont les duales fournissent des coupes. La boucle convergerait alors vers l'optimum de M3 + M5, au lieu d'appliquer une correction heuristique.

Les **scénarios de panne** ont aussi leurs limites. Ils gèlent le réseau de S0 et ne testent qu'un aléa à la fois. Ils ne disent rien de la probabilité des pannes. Une approche **stochastique**, avec des scénarios pondérés par leur probabilité et un réseau conçu pour minimiser le coût attendu, ou **robuste**, avec le pire cas sur un ensemble d'incertitude de la demande, serait la suite naturelle du chapitre 8.

## 9.4 La taille des instances

Toutes les instances se résolvent en moins d'une demi-seconde. Le plus gros modèle est M5 : 9 408 variables, résolu en 0,04 s. Le passage à l'échelle d'un opérateur national (plusieurs milliers de sites) poserait trois problèmes :
- **M5 grossit comme stations × liens × créneaux × classes.** Un multiflot par station devient vite énorme. Une génération de colonnes (chemins ajoutés à la demande) ou une agrégation par nœud d'agrégation garderait le modèle traitable.
- **M3 et M4 sont des PLM à faible relaxation.** Leur écart d'intégralité, déjà élevé (84,5 % pour M3), allongerait fortement le branch-and-bound. Il faudrait des inégalités valides et un découpage régional.
- **M7 avec MTZ** ne tiendrait pas au-delà de quelques dizaines de sites. Il faudrait des contraintes d'élimination de sous-tours ajoutées à la volée.

La structure de la chaîne reste valable à cette échelle : chaque module communique par des tables, et on peut en changer la formulation sans toucher aux autres.

## 9.5 L'application

(Détail au chapitre 7.)
- **Un seul utilisateur.** La base SQLite est locale, et deux calculs simultanés écriraient dans les mêmes tables. Un usage partagé demanderait une base serveur (PostgreSQL), des scénarios propres à chaque utilisateur et une file de calculs.
- **Calcul bloquant.** La page attend la fin de la résolution. C'est sans conséquence à cette taille, mais il faudrait des calculs en arrière-plan pour de grandes instances.
- **Fond de carte en ligne.** Hors connexion, les stations et les liens restent affichés, sur fond gris.
- **Rétroaction limitée à la planification.** On ne peut pas encore imposer une coupure de lien à M5 depuis la page Scénarios.

## 9.6 Perspectives prioritaires

Si le projet continuait, voici l'ordre que nous proposons, du meilleur rapport intérêt/effort au moins bon :

1. **Boucle M2 → M1** : la plus simple à automatiser, sur le modèle de la rétroaction M5 → M3, et elle agit dès le scénario de référence (30 conflits résiduels sur S0).
2. **Plafonner la rétroaction M5 → M3** à la plage de validité des duales : quelques lignes dans `core/pipeline.py`, pour corriger la surestimation mesurée au chapitre 6.
3. **Conception conjointe M3 + M4** : c'est là que se trouve le plus gros gain potentiel, puisque la sécurisation coûte presque la moitié du backbone (1,76 M DT contre 3,75 M DT sur S0).
4. **Scénarios stochastiques** pondérés par la probabilité des pannes, pour passer de « que se passe-t-il si… » à « quel réseau coûte le moins en moyenne ».
5. **Données réelles** : la perspective la plus précieuse, mais aussi celle qui dépend le moins de nous.
