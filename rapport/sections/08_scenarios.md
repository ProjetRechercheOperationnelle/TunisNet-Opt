# 8. Scénarios

*Rédaction : Membre 3. Code : `core/scenarios.py`, page `app/vues/4_Scenarios.py`, tests `tests/test_scenarios.py`.*

Ce chapitre fait tourner la chaîne sur les 7 scénarios prédéfinis. Il montre comment une décision ou un aléa se propage d'un module à l'autre. Tous les chiffres viennent d'un seul calcul de la chaîne intégrée (M1 à M7). Les 40 résolutions sont toutes optimales, et chaque modèle se résout en moins d'une demi-seconde.

## Fonctionnement

Un scénario est défini par un **type** et une **liste de modifications des données d'entrée**. Il est enregistré dans la table `scenarios`. Tous ses résultats sont écrits sous son identifiant, ce qui permet de comparer des scénarios dans la même base.

| Type | Traitement |
|---|---|
| Référence, planification | Les modifications sont appliquées aux tables d'entrée, puis la chaîne complète tourne (M1 → M7). |
| Panne | Le réseau de la référence S0 est gelé, la panne est appliquée, puis la chaîne d'exploitation tourne (M1 en mode exploitation → M5 → M6 → M7). |

Après le calcul, les tables d'entrée modifiées sont **restaurées**, même en cas d'erreur. Un scénario ne touche donc jamais aux fichiers de `data/raw/` ni aux autres scénarios, ce que vérifient les tests.

Une modification peut :
- multiplier un paramètre, par exemple `budget_dt × 0,7` ;
- multiplier une colonne, éventuellement filtrée, par exemple `croissance × 1,2` pour la phase t = 2 seulement ;
- remplacer une colonne.

Pour les pannes, le site ou le lien touché peut être choisi par l'utilisateur. Sinon, il est choisi automatiquement sur S0, comme le cas le plus défavorable :
- **D1** : le site qui sert le plus d'abonnés ;
- **D2** : le lien de M3 le plus chargé ;
- **D3** : la délégation de ce même site, pour que la coupure touche au moins un site ouvert.

Le choix effectif est enregistré avec le scénario.

La page **Scénarios** de l'application permet de lancer les 7 scénarios prédéfinis et d'en créer d'autres en composant des modifications. Elle compare jusqu'à 3 scénarios côte à côte : statut de chaque module, KPI, écarts relatifs à la référence, export Excel.

| Scénario | Type | Modifications |
|---|---|---|
| S0 | référence | aucune |
| P1 | planification | budget de M1 × 0,7 |
| P2 | planification | coûts d'installation des sites, coûts fixes et coûts de capacité des fibres × 1,3 |
| P3 | planification | abonnés × 1,3 et croissance de la phase 2 × 1,2 |
| D1 | panne | panne d'un site (par défaut S09, qui sert 10 945 abonnés) |
| D2 | panne | coupure d'une fibre (par défaut L12, A6–C1, la plus chargée) |
| D3 | panne | coupure d'électricité de 8 h sur une délégation (par défaut La Marsa, celle de S09) |

## Résultats des scénarios de planification

### Conception du réseau (M1 à M4)

| Indicateur | S0 | P1 | P2 | P3 |
|---|---|---|---|---|
| **M1** Couverture | 88,3 % | 75,6 % | 79,4 % | 76,0 % |
| Abonnés non servis | 16 816 | 35 019 | 29 642 | 44 837 |
| Stations ouvertes | 16 | 13 | 13 | 16 |
| Coût d'installation (DT) | 4 324 000 | 3 078 000 | 4 222 400 | 4 348 000 |
| **M2** Canaux activés | 4 | 4 | 4 | 4 |
| Conflits modérés résiduels | 30 | 34 | 17 | 35 |
| Coût M2 : licences + pénalité (DT) | 330 557 | 339 539 | 265 309 | 349 353 |
| **M3** Fibre activée (km) | 130,0 | 98,0 | 113,2 | 126,7 |
| Capacité phase 2 (Gbps) | 39,7 | 31,4 | 35,6 | 54,0 |
| Coût actualisé du backbone (DT) | 3 751 559 | 2 843 933 | 4 244 642 | 3 741 112 |
| **M4** Liens de secours construits | 4 | 3 | 5 | 6 |
| Coupures entièrement protégées | 9 / 19 | 6 / 15 | 10 / 16 | 11 / 19 |
| Trafic protégé acheminé (toutes coupures) | 97,0 % | 95,7 % | 97,5 % | 97,6 % |
| Pire coupure, trafic non protégé (Mbps) | 960 | 960 | 960 | 1 136 |
| Coût M4 : secours + capacité + pénalité (DT) | 1 757 572 | 1 404 136 | 2 184 917 | 2 291 447 |

### Exploitation (M5 à M7)

| Indicateur | S0 | P1 | P2 | P3 |
|---|---|---|---|---|
| **M5** Demande servie | 94,5 % | 95,7 % | 93,9 % | 84,3 % |
| Trafic critique servi | 92,0 % | 90,5 % | 91,0 % | 93,3 % |
| Best effort écrêté (Mbps) | 2 793 | 1 462 | 2 728 | 13 642 |
| Charge maximale d'un lien | 80,0 % | 80,0 % | 77,4 % | 63,6 % |
| Liens saturés (π > 0) | 0 | 0 | 0 | 0 |
| Stations limitées par la radio (ν > 0) | 13 / 16 | 10 / 13 | 12 / 13 | 16 / 16 |
| **M6** Coût énergétique (DT/jour) | 457,1 | 392,9 | 382,8 | 472,4 |
| Consommation (kWh/jour) | 1 660 | 1 422 | 1 387 | 1 714 |
| **M7** Sites visités | 6 | 7 | 7 | 6 |
| Priorité traitée | 50,8 % | 58,9 % | 57,7 % | 51,6 % |
| Distance (km) | 80,4 | 86,0 | 87,1 | 98,3 |

**P1, budget −30 %.**
- **Conception.** M1 n'ouvre plus que 13 stations : la couverture perd 12,7 points et 18 000 abonnés de plus ne sont pas servis. Le reste de la conception se réduit en proportion : 32 km de fibre et 908 000 DT de backbone en moins. Les économies de M1 (1,25 M DT) et de M3 (0,91 M DT) sont du même ordre : une coupe de budget en amont se répercute en aval.
- **Exploitation.** Avec moins d'abonnés rattachés, le réseau restant est moins chargé : M5 sert une plus grande part d'une demande plus petite (95,7 %). M6 économise 14 % d'énergie. M7 visite un site de plus, car il y a moins de candidats et ils sont plus proches.
- **Sécurisation.** Le réseau est plus petit et presque en arbre : M4 ne protège entièrement que 6 coupures sur 15.

**P2, coûts ×1,3.**
- **Conception.** M1 ouvre aussi 13 stations, mais pas les mêmes qu'en P1. Le backbone coûte 13 % de plus que S0 avec 17 km de fibre en moins : la hausse des prix l'emporte sur la réduction du réseau. M2 profite d'un réseau moins dense : 17 conflits modérés au lieu de 30.
- **Sécurisation.** M4 construit davantage de secours (5) et la pénalité baisse. Comme les coûts fixes des secours augmentent eux aussi, le coût de M4 monte à 2,18 M DT (+24 %).

**P3, demande en hausse.**
- **Conception.** Avec 30 % d'abonnés en plus, les 16 stations ouvertes sont saturées : la couverture tombe à 76 %, car la contrainte de charge ρ limite le nombre d'abonnés servis. La capacité du backbone en phase 2 augmente de 36 % (54 Gbps) et la sortie du cœur atteint 57 %. Le coût du backbone ne bouge presque pas : la capacité ne représente que 6 % de ce coût, et M1 a ouvert des stations un peu plus faciles à raccorder.
- **Exploitation.** P3 est le seul scénario où **toutes** les stations sont limitées par la radio (16 sur 16). M5 écrête 13,6 Gbps de best effort et la demande servie tombe à 84,3 %, alors que la fibre reste peu chargée (63,6 % au plus, aucun π > 0). Le goulot d'étranglement est donc le spectre (M2), pas le backbone (M3). La rétroaction M5 → M3 n'a rien à corriger, et c'est la duale ν qui indique où ajouter des canaux.
- **Sécurisation.** M4 construit 6 secours, mais la pire coupure laisse 1,1 Gbps sans protection.

**Lecture d'ensemble.** Le levier le plus fort est le **budget de M1**. Il fixe le nombre de stations, et donc la couverture, le nombre de raccordements fibre, la densité d'interférence et la taille de la tournée. Les coûts unitaires (P2) changent surtout le coût. La hausse de la demande (P3) déplace le goulot d'étranglement vers la radio. Aucun scénario de planification ne sature la fibre : le backbone de M3, dimensionné à 80 % d'utilisation, garde une marge suffisante.

## Résultats des scénarios de panne

Les pannes gèlent le réseau de S0 : les stations, les canaux, la fibre et les secours restent ceux de S0. M2, M3 et M4 ne tournent donc pas. M1 tourne en mode exploitation : il garde les stations de S0 et réaffecte seulement les zones. Ce seul recalcul fait bouger M5 de quelques dixièmes de point, même sans panne qui le concerne (94,2 % au lieu de 94,5 % en D3).

| Indicateur | S0 | D1 : panne de S09 | D2 : fibre L12 coupée | D3 : électricité coupée à La Marsa |
|---|---|---|---|---|
| **M1** Couverture | 88,3 % | 82,3 % | 88,3 % | 88,3 % |
| Stations en service | 16 | 15 | 16 | 16 |
| **M5** Demande servie | 94,5 % | 93,2 % | 90,2 % | 94,2 % |
| Trafic critique servi | 92,0 % | 91,4 % | 92,0 % | 92,0 % |
| Best effort écrêté (Mbps) | 2 793 | 3 389 | 5 851 | 2 995 |
| Charge maximale d'un lien | 80 % | 80 % | **100 %** | 80 % |
| Liens saturés (π > 0) | 0 | 0 | **1** (L23) | 0 |
| **M6** Coût énergétique (DT/jour) | 457,1 | 431,3 | 457,1 | 448,1 |
| Énergie non fournie (kWh) | 0 | 0 | 0 | **7,0** |
| λ maximal (DT/kWh) | 0,4 | 0,4 | 0,4 | **50** |
| **M7** Sites obligatoires | 1 | **2** | 1 | 1 |
| Priorité traitée | 50,8 % | 50,6 % | 50,8 % | 51,2 % |
| Distance (km) | 80,4 | 75,5 | 80,4 | 80,4 |

### D1 : panne de S09, le site qui sert le plus d'abonnés

- **M1.** La couverture passe de 88,3 % à **82,3 %**. La zone Z21 (6 058 abonnés) est reprise par S07. Les zones Z19 et Z20 (4 887 abonnés) ne sont plus servies (détail au chapitre 5.1).
- **M5.** S07 hérite du trafic de Z21 et dépasse sa capacité radio : 607 Mbps de plus y sont écrêtés, et 264 Mbps sur S16. La demande servie baisse de 1,3 point. Le trafic critique écrêté reste le même (1 139 Mbps, celui de la station bloquée par la latence). Son pourcentage baisse seulement parce que la demande critique totale diminue avec les zones perdues.
- **M6.** Avec une station de moins à alimenter, la facture baisse de 26 DT par jour. C'est une « économie » sans intérêt, puisque 4 887 abonnés ne sont plus servis.
- **M7.** S09, en panne, devient un **site obligatoire**. La tournée le place en deuxième position (arrivée vers 9 h 10) et réorganise les autres visites : 6 sites, 75,5 km, retour au dépôt à 15 h 31.

D1 est le scénario qui traverse toute la chaîne d'exploitation : une seule panne modifie les rattachements (M1), la charge radio (M5), la consommation (M6) et la tournée (M7).

### D2 : coupure de la fibre L12 (A6–C1), la plus chargée de S0

- **M4 a joué son rôle.** Dans le calcul de M4, la coupure de L12 ne laissait aucun trafic protégé sans chemin. En exploitation, le trafic critique est **intégralement maintenu** (92,0 % servi, comme sur S0). Il passe par le lien de secours **L23** (S05–A6) construit par M4.
- **Le prix est payé par le best effort.** L23 n'a été dimensionné que pour le trafic protégé. Pour la demande de la phase 2, il sature de 8 h à 24 h (4 créneaux à 100 %), avec une duale **π = 0,30 DT/Mbps** par créneau. M5 écrête 3,1 Gbps de best effort en plus, surtout sur S16 (+2,56 Gbps) et S04 (+0,56 Gbps). La demande servie tombe à **90,2 %**.
- **Lecture des duales.** D2 est le seul des 7 scénarios où une duale de fibre est non nulle et non dégénérée. La page **Valeurs duales** recommande donc de renforcer L23. La valeur indiquée est 1 000 × Σ_h π ≈ 1 200 DT par jour et par Gbps : c'est elle qu'utilise la rétroaction M5 → M3 (chapitre 6).

D2 confirme la répartition des rôles : M4 garantit la **survie** du trafic protégé, et M5 mesure ce que la coupure coûte au **reste** du trafic.

### D3 : coupure d'électricité de 8 h sur la délégation de La Marsa

- **M6.** La délégation de La Marsa ne contient qu'une station ouverte, S09. Pendant la coupure, sa batterie fournit 9,4 kWh au créneau 16 h–20 h, mais il manque encore **7,0 kWh** : une autonomie de 4,3 h au pic ne couvre pas 8 h de coupure. À ce créneau, la duale λ atteint **50 DT/kWh**, soit la pénalité de l'énergie non fournie. Un kWh de batterie en plus y vaudrait 47,2 DT, contre 0,11 DT hors coupure. La facture baisse (448 DT au lieu de 457), car le site n'achète rien pendant la coupure. Le vrai coût est l'énergie non fournie.
- **M7.** La priorité de S09 passe de 14,7 à 16,4 (terme énergie de M6). Ce site était déjà dans la tournée de S0 : l'ordre des visites ne change pas, seule la priorité traitée augmente (51,2 %).
- **M1 et M5** ne sont pas touchés, puisque le réseau radio et la fibre restent intacts.

D3 donne la recommandation la plus nette des 7 scénarios : agrandir la batterie de S09. Un kWh de stockage en plus y vaut plus de 400 fois plus pendant une coupure qu'en temps normal.

## Synthèse

| Scénario | Module le plus touché | Ressource limitante (duale) | Recommandation |
|---|---|---|---|
| P1 | M1 (couverture −12,7 points) | budget | le budget fixe toute la chaîne : à arbitrer en premier |
| P2 | M3, M4 (coûts +13 % et +24 %) | — | réseau plus petit mais plus cher : renégocier les coûts fixes de la fibre |
| P3 | M5 (84,3 % de la demande servie) | radio, ν > 0 sur les 16 stations | ajouter des canaux (M2), pas de la fibre |
| D1 | M1, M5, M7 | radio de S07 | redondance radio autour des stations majeures |
| D2 | M5 (demande servie −4,3 points) | fibre L23, π = 0,30 | renforcer le secours L23 (rétroaction M5 → M3) |
| D3 | M6 (7 kWh non fournis) | énergie, λ = 50 | agrandir la batterie de S09 |

Les scénarios confirment l'intérêt d'une chaîne reliée par une base commune. Chaque perturbation part d'un module et se lit dans les suivants. Les valeurs duales de M5 et M6 désignent ensuite la ressource à renforcer : le spectre en P3, la fibre en D2, le stockage en D3.

## Reproduire

Depuis la page **Chaîne complète** (un scénario) ou la page **Scénarios** (plusieurs), ou en Python :

```python
from core.db import init_db
from core.scenarios import lancer_scenario
db = init_db()
for s in ["S0", "P1", "P2", "P3", "D1", "D2", "D3"]:
    lancer_scenario(db, s)     # S0 d'abord : les pannes gèlent son réseau
```
