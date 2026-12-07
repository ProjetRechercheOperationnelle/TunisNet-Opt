# 8. Scénarios

*Rédaction : Membre 3. Code : `core/scenarios.py`, page `app/pages/4_Scenarios.py`, tests `tests/test_scenarios.py`.*

> **État.** Ce chapitre est rédigé jusqu'à M3. Les résultats de M4 à M7 et ceux des scénarios D2 et D3, qui agissent sur M5 et M6, seront ajoutés quand ces modules seront intégrés.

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
| D2 | panne | coupure d'une fibre (par défaut L12, A6–C1, 5,4 Gbps) |
| D3 | panne | coupure d'électricité de 8 h sur une délégation |

## Résultats des scénarios de planification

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

**P1, budget −30 %.** M1 n'ouvre plus que 13 stations : la couverture perd 12,7 points et 18 000 abonnés de plus ne sont pas servis. Le reste de la chaîne se réduit en proportion : 32 km de fibre et 908 000 DT de backbone en moins. Les économies de M1 (1,25 M DT) et de M3 (0,91 M DT) sont du même ordre : une coupe de budget en amont se répercute en aval.

**P2, coûts ×1,3.** M1 ouvre aussi 13 stations, mais pas les mêmes qu'en P1. Le backbone coûte 13 % de plus que S0 avec 17 km de fibre en moins : la hausse des prix l'emporte sur la réduction du réseau. M2 profite d'un réseau moins dense : 17 conflits modérés au lieu de 30.

**P3, demande en hausse.** Avec 30 % d'abonnés en plus, les 16 stations ouvertes sont saturées : la couverture tombe à 76 %, car la contrainte de charge ρ limite le nombre d'abonnés servis. La capacité du backbone en phase 2 augmente de 36 % (54 Gbps) et la sortie du cœur atteint 57 %. Le coût du backbone ne bouge presque pas : la capacité ne représente que 6 % de ce coût, et M1 a ouvert des stations un peu plus faciles à raccorder.

**Lecture d'ensemble.** Le levier le plus fort est le **budget de M1**. Il fixe le nombre de stations, et donc la couverture, le nombre de raccordements fibre et la densité d'interférence. Les coûts unitaires (P2) et la demande (P3) modifient surtout le coût et la charge, pas la structure du réseau.

## Scénario de panne D1 (réseau de S0, M1 en exploitation)

La panne du site S09, celui qui sert le plus d'abonnés, fait passer la couverture de 88,3 % à **82,3 %**.
- La zone Z21 (6 058 abonnés) est reprise par S07.
- Les zones Z19 et Z20 (4 887 abonnés) ne sont plus servies.

Le détail est donné au chapitre 5.1. La suite de la chaîne d'exploitation (M5 → M7) sera ajoutée avec ces modules.

## Reproduire

Depuis la page Scénarios, ou en Python :

```python
from core.db import init_db
from core.scenarios import lancer_scenario
db = init_db()
for s in ["S0", "P1", "P2", "P3", "D1"]:
    lancer_scenario(db, s)     # S0 d'abord : les pannes gèlent son réseau
```
