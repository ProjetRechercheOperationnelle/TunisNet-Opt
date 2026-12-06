# 5.1 M1 : choix des antennes et affectation des abonnés (PLNE)

*Rédaction : Membre 1. Code : `modules/m1_antennes/model.py`, onglet `app/onglets/m1.py`, tests `tests/test_m1.py`.*

## Problème

L'opérateur dispose de sites candidats pour installer des stations de base. Il doit décider lesquels ouvrir, dans la limite d'un budget, et rattacher chaque zone de demande à un site ouvert qui l'atteint. Chaque site a deux capacités à respecter : le nombre d'abonnés qu'il peut gérer et sa capacité radio, dont on ne peut utiliser qu'une part ρ.

Contraintes métier :
- les sites existants sont conservés ;
- une zone sensible (hôpital, aéroport, ministères…) doit être servie et se trouver à portée d'au moins deux sites ouverts, pour rester couverte si l'un tombe en panne.

M1 est le premier module de la chaîne. La demande par site qu'il produit (table `demande`) alimente M2 (fréquences), M3 (backbone) et M5 (routage).

## Modèle

**Ensembles**

| Ensemble | Signification |
|---|---|
| $I$ | sites candidats |
| $J$ | zones de demande |
| $A = \{(i,j) : d_{ij} \le r_i\}$ | couples à portée |
| $N(j) = \{i : (i,j) \in A\}$ | sites qui atteignent la zone $j$ |
| $S \subseteq J$ | zones sensibles |
| $E \subseteq I$ | sites existants |
| $F \subseteq I$ | sites en panne |

**Paramètres**

| Paramètre | Signification |
|---|---|
| $w_j$ | abonnés de la zone $j$ |
| $q_j = w_j \cdot \text{débit}_j$ | demande de la zone $j$ (Mbps) |
| $d_{ij}$ | distance zone-site (km) |
| $c_i$ | coût d'installation du site $i$ |
| $K_i$ | capacité du site $i$ en abonnés |
| $D_i$ | capacité radio du site $i$ (Mbps) |
| $\rho$ | taux de charge maximal |
| $B$ | budget |
| $P$ | nombre maximal de sites |
| $M \gg \varepsilon_1, \varepsilon_2$ | poids de l'objectif |

**Variables** (toutes binaires)
- $x_i = 1$ si le site $i$ est ouvert ;
- $z_{ij} = 1$ si la zone $j$ est rattachée au site $i$, pour $(i,j) \in A$ ;
- $u_j = 1$ si la zone $j$ n'est pas servie.

$$
\min\; M \sum_{j} w_j u_j \;+\; \varepsilon_1 \sum_{(i,j)\in A} d_{ij} w_j z_{ij} \;+\; \varepsilon_2 \sum_i c_i x_i
$$

| Contrainte | Portée | Rôle |
|---|---|---|
| $\sum_{i \in N(j)} z_{ij} + u_j = 1$ | $\forall j$ | chaque zone est rattachée à un seul site, ou non servie |
| $z_{ij} \le x_i$ | $\forall (i,j) \in A$ | rattachement à un site ouvert uniquement |
| $\sum_j w_j z_{ij} \le K_i x_i$ | $\forall i$ | capacité en abonnés |
| $\sum_j q_j z_{ij} \le \rho D_i x_i$ | $\forall i$ | capacité radio, avec une marge de $1-\rho$ |
| $u_j = 0$ et $\sum_{i \in N(j)} x_i \ge 2$ | $\forall j \in S$ | zone sensible servie et doublement couverte |
| $\sum_i c_i x_i \le B$ | | budget |
| $\sum_i x_i \le P$ | | nombre maximal de sites |
| $x_i = 1$ pour $i \in E \setminus F$, $x_i = 0$ pour $i \in F$ | | sites existants imposés, sites en panne exclus |

**Classe.** C'est un PLNE (problème de localisation de stations avec capacités et affectation unique). L'affectation unique, une zone vers un seul site, impose $z$ entier : une zone correspond à un quartier rattaché à une station.

**Objectif hiérarchisé.** Les poids sont $M = 1000$ par abonné non servi, $\varepsilon_1 = 10^{-3}$ et $\varepsilon_2 = 10^{-4}$. Un seul abonné non servi coûte donc plus cher que les deux autres termes réunis sur des écarts réalistes : un site de 300 000 DT ne pèse que 30. Le modèle maximise d'abord la couverture. À couverture égale, il préfère les rattachements les plus courts, puis la solution la moins chère.

**Mode exploitation (scénarios de panne).**
- Le réseau d'un scénario déjà résolu est gelé : $x_i$ est fixé à 1 pour ses sites ouverts sauf ceux en panne, et à 0 pour tous les autres.
- Seule l'affectation est recalculée.
- Le budget et la double couverture ne s'appliquent plus.
- Une zone sensible non servie est pénalisée 10 fois plus au lieu de rendre le modèle infaisable : en cas de panne, on veut la meilleure couverture possible, pas une absence de réponse.

**Infaisabilité.** Si le modèle est infaisable, Gurobi calcule un ensemble irréductible de contraintes incompatibles (IIS). M1 le traduit en message clair, affiché dans l'interface. Exemple avec un budget de 1 776 000 DT :

> M1 infaisable : budget insuffisant (1 776 000 DT) ; double couverture impossible pour les zones sensibles Z08, Z17, Z36 ; sites imposés (existants ou en panne) : S04, S07, S18.

## Taille et résolution

Sur le jeu `normale` (25 sites, 50 zones, 115 couples à portée), le modèle compte **190 variables binaires et 234 contraintes**. Gurobi le résout à l'optimum en **moins de 0,06 s**, avec un écart d'optimalité demandé de 1 %. Il reste donc largement sous la limite de taille de la licence d'essai (2 000 variables).

## Relaxation continue et écart d'intégralité

**Principe.** On résout aussi la relaxation continue de M1, où $x$, $z$ et $u$ peuvent prendre toute valeur entre 0 et 1. On peut alors ouvrir une fraction de site et partager une zone entre plusieurs sites.
- Son objectif est une **borne inférieure** de celui du PLNE.
- Sa couverture est donc une **borne supérieure** de la couverture qu'aucune solution entière ne peut dépasser.

Les deux valeurs sont calculées après chaque résolution par `M1Antennes.relaxation()` et affichées dans l'onglet M1.

| Budget | Couverture PLNE | Couverture borne PL | Écart d'intégralité (objectif) | Sites fractionnaires dans la relaxation |
|---|---|---|---|---|
| 0,5 × B (2,22 M DT) | 63,1 % | 66,9 % | 10,3 % | 1 |
| 0,7 × B (P1) | 75,6 % | 83,4 % | 31,8 % | 3 |
| **B (S0)** | **88,3 %** | **93,7 %** | **46,6 %** | **4** |
| 1,2 × B | 94,1 % | 97,1 % | 51,4 % | 4 |
| 1,6 × B | 98,0 % | 98,9 % | 46,4 % | 1 |

**Lecture.**
- **La relaxation est une borne faible.** En S0, elle promet 93,7 % de couverture, contre 88,3 % atteignables en nombres entiers.
- **L'écart vient de la relaxation, pas de la solution entière.** Le PLNE est résolu à l'optimum (écart de 1 % au plus). C'est donc la borne qui est trop optimiste.
- **Ce qui crée l'écart.** La relaxation ouvre partiellement 4 sites, ce qui reste sous le budget. Elle peut aussi partager une zone entre plusieurs sites, pour remplir chaque capacité jusqu'à ρ. Aucune de ces deux libertés n'existe en réalité.
- **Un arrondi ne suffit pas.** Arrondir la solution continue violerait soit le budget (sites fractionnaires arrondis à 1), soit la couverture (arrondis à 0). Il faut donc vraiment un PLNE. Gurobi comble l'écart en 0,07 s par des coupes et un branchement.
- **Où l'écart est faible.**
  - Avec un budget serré (0,5 × B), presque tout l'argent va aux sites imposés : sites existants et double couverture des zones sensibles. La relaxation a donc peu de liberté.
  - Avec un budget large (1,6 × B), la limite des 22 sites est atteinte. Le plafond de 98,9 % correspond à toutes les zones atteignables, puisque Sidi Thabet n'est à portée d'aucun site.

## Résultats

| Scénario | Paramètre modifié | Couverture | Abonnés non servis | Sites ouverts | Coût | Charge moyenne | Charge max |
|---|---|---|---|---|---|---|---|
| S0 référence | budget 4,44 M DT | **88,3 %** | 16 816 | 16 / 25 | 4 324 000 DT | 68,3 % | 84,7 % |
| P1 | budget −30 % (3,11 M DT) | 75,6 % | 35 019 | 13 / 25 | 3 078 000 DT | 72,6 % | 84,7 % |
| D1 | panne de S09, réseau S0 gelé | 82,3 % | 25 454 | 15 / 25 | 3 902 000 DT | 68,0 % | 84,7 % |

![Carte de la solution S0](../figures/m1_carte_S0.png)

*Figure 5.1. Solution S0. Triangles : sites ouverts, colorés selon leur charge (vert < 60 %, orange < 80 %, rouge au-delà), avec un contour noir pour les sites existants ; en gris, les sites non ouverts. Cercles : zones, de taille proportionnelle au nombre d'abonnés, en bleu si elles sont servies et en rouge sinon. Contour violet : zones sensibles.*

**Lecture de la solution S0.**
- Les 16 sites ouverts couvrent le centre dense. Les 9 zones non servies regroupent 16 816 abonnés :
  - 5 zones de l'ouest de la Manouba : Mornaguia, Jedaida, Tebourba, El Battan, Borj El Amri ;
  - Kalâat el-Andalous et Sidi Thabet au nord. Sidi Thabet n'est à portée d'aucun site candidat ;
  - Hammam Chott au sud-est ;
  - La Goulette.

  Chacune compte 1 000 à 3 100 abonnés. Les servir demanderait d'ouvrir un site de plus, alors que le reste du budget ne suffit pour aucun.
- Le budget est presque entièrement utilisé (4,32 M DT sur 4,44 M DT) : aucun site supplémentaire n'entre dans le reste.
- La charge maximale reste à 84,7 %, juste sous ρ = 85 %. La contrainte radio est donc active sur les sites les plus demandés.
- Les 6 zones sensibles sont servies et chacune est à portée d'au moins 2 sites ouverts.

![Couverture selon le budget](../figures/m1_budget_couverture.png)

*Figure 5.2. Couverture optimale selon le budget, de 0,5 à 1,6 fois le budget de référence ; le nombre de sites ouverts est annoté sur chaque point.*

**Sensibilité au budget.**
- Le modèle est infaisable à 1,78 M DT et réalisable à 2,22 M DT : le seuil se situe entre les deux. En dessous, on ne peut plus financer les sites existants et la double couverture des zones sensibles.
- Entre 2,2 et 3,6 M DT, chaque tranche d'environ 450 000 DT apporte 5 à 7 points de couverture.
- Au-delà du budget de référence, le gain ralentit : +3,8 points pour +10 % de budget, puis moins de 1 point entre 1,4 et 1,6 fois le budget.
- La couverture plafonne à 98 %, car une zone n'est à portée d'aucun site, et la limite de 22 sites est atteinte.

Le budget de référence se situe donc au début de la zone de rendements décroissants.

**Panne d'un site (D1).**
- S09, le site qui sert le plus d'abonnés, tombe en panne. Il servait La Marsa, Le Kram et Carthage, soit 10 945 abonnés. Le réseau S0 est gelé et seule l'affectation est recalculée.
- Le modèle fait passer La Marsa (6 058 abonnés) sur S07. S07 n'ayant plus assez de capacité, il abandonne La Soukra (3 751 abonnés) : l'échange est favorable, puisqu'il sert plus d'abonnés.
- Le Kram et Carthage ne sont à portée d'aucun site ouvert ayant encore de la marge : elles ne sont plus servies.
- Au total, 8 638 abonnés perdent le service au lieu de 10 945, et la couverture passe de 88,3 % à 82,3 %.
- Ce chiffre mesure la résilience du réseau S0 sans aucun investissement supplémentaire.

## Validation

`tests/test_m1.py` vérifie automatiquement sur le jeu `mini` que :
- le modèle se résout ;
- le budget, le nombre maximal de sites, les deux capacités et les sites existants sont respectés ;
- chaque zone sensible est servie et doublement couverte ;
- la demande écrite dans `demande` est égale à la demande des zones servies ;
- un budget trop faible donne un statut `infaisable` dont le message cite le budget ;
- la relaxation continue borne bien la solution entière : objectif PL ≤ objectif PLNE, et couverture PL ≥ couverture PLNE ;
- en mode exploitation, le site en panne disparaît et les autres sites restent ouverts.

## Limites

- **Rattachement.** Une zone est rattachée à un seul site, alors qu'en réalité les abonnés d'un quartier se répartissent entre plusieurs cellules. La relaxation continue donne une borne optimiste de ce que permettrait un partage des zones.
- **Portée.** La portée est un disque fixe, sans relief ni bâtiments.
- **Interférences.** Elles ne sont pas prises en compte dans M1 : c'est le rôle de M2. Si M2 ne peut pas fournir à un site la capacité radio supposée par M1, il faut relancer M1 avec des capacités réduites.
