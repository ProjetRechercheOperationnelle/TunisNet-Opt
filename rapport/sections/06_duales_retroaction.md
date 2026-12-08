# 6. Valeurs duales et rétroaction M5 → M3

*Rédaction : Membres 5 et 6. Code : `core/duales.py`, `core/pipeline.py` (`retroaction_m5_m3`), page `app/vues/5_Duales.py`, tests `tests/test_retroaction.py`.*

Les modules M5 (routage) et M6 (énergie) sont des **programmes linéaires** : leurs valeurs duales sont lues directement après la résolution. Ce chapitre explique :
- ce qu'elles mesurent ;
- comment écarter celles qui ne veulent rien dire ;
- ce qu'elles recommandent sur les 7 scénarios ;
- comment M5 les renvoie à M3 pour corriger le dimensionnement du backbone.

## 6.1 Ce que mesure une valeur duale

La duale d'une contrainte de ressource est le **gain de l'objectif pour une unité de ressource en plus**, toutes les autres décisions étant réoptimisées. Gurobi la donne avec sa **plage de validité** $[\text{SARHSLow}, \text{SARHSUp}]$ : tant que le second membre reste dans cette plage, la base optimale ne change pas et le gain est linéaire.

| Duale | Module | Contrainte | Unité | Lecture |
|---|---|---|---|---|
| $\pi_{lh}$ | M5 | capacité de la fibre $l$ au créneau $h$ | DT par Mbps | revenu gagné avec 1 Mbps de fibre en plus |
| $\nu_{ih}$ | M5 | capacité radio de la station $i$ | DT par Mbps | revenu gagné avec 1 Mbps radio en plus |
| $\mu_{ih}$ | M5 | latence moyenne du trafic critique de $i$ | DT par Mbps·ms | gain si la limite de latence était relâchée |
| $\lambda_{ih}$ | M6 | bilan énergétique du site $i$ | DT par kWh | coût d'un kWh de plus consommé |
| duale de $s \le Smax$ | M6 | capacité de la batterie | DT par kWh | valeur d'un kWh de stockage en plus |

M5 et M6 écrivent ces duales et leurs plages dans `out_m5` et `out_m6`. La page **Valeurs duales** les présente par ressource et en tire un tableau « À renforcer en priorité ».

## 6.2 Écarter les duales dégénérées

Une duale non nulle **ne signifie pas toujours** qu'une ressource en plus rapporte quelque chose. Quand une contrainte est juste saturée sans être la cause d'un écrêtement, la solution est **dégénérée**. Gurobi peut alors renvoyer $\pi > 0$, mais avec une plage de validité qui s'arrête à la capacité actuelle : la première unité en plus ne rapporte déjà plus rien.

**Expérience.** Nous avons relancé la chaîne en dimensionnant M3 sans marge ($\theta = 0$ au lieu de 20 %). Plusieurs fibres atteignent alors **100 % de charge**, mais la demande servie ne bouge pas (94,5 %) et aucune duale π n'est utile. La radio limite le trafic avant la fibre : une fibre pleine n'est pas forcément une fibre limitante.

**Règle retenue** (`core/duales.py`, fonction `duales_utiles`). Une duale n'est retenue que si :

$$|\text{duale}| > 10^{-9} \quad\text{et}\quad \text{SARHSUp} > b + 10^{-4}\,|b| + 10^{-2}$$

où $b$ est le second membre actuel. Autrement dit, la plage de validité doit dépasser la capacité actuelle.

**Piège de signe de la contrainte radio.** Gurobi stocke la contrainte radio de M5 sous la forme $-\sum v \le Rad_i - \sum d$. Son second membre n'est donc pas la capacité radio, mais $Rad_i - \text{servi} - \text{écrêté}$. Le comparer à la capacité éliminait à tort toutes les stations. La page Duales passe le bon second membre.

Sans ce filtre, une première version de la rétroaction réagissait à une duale dégénérée : elle faisait installer de la capacité de fibre qui ne servait à rien.

## 6.3 Ce que disent les duales sur les 7 scénarios

| Scénario | π utiles (fibre) | ν > 0 (radio) | μ > 0 (latence) | λ max (DT/kWh) | kWh de batterie (DT) |
|---|---|---|---|---|---|
| S0 | 0 | 13 / 16 | 1 (S01) | 0,4 | 0,11 |
| P1 | 0 | 10 / 13 | 1 | 0,4 | 0,11 |
| P2 | 0 | 12 / 13 | 1 | 0,4 | 0,11 |
| P3 | 0 | **16 / 16** | 1 | 0,4 | 0,11 |
| D1 | 0 | 11 / 15 | 1 | 0,4 | 0,11 |
| D2 | **1 (L23, π = 0,30)** | 10 / 16 | 1 | 0,4 | 0,11 |
| D3 | 0 | 12 / 16 | 1 | **50** | **47,2** |

Trois messages ressortent :
- **La radio est la ressource rare du réseau.** ν = 0,3 DT/Mbps, le revenu du best effort, sur 10 à 16 stations selon le scénario. En P3, toutes les stations sont limitées : ajouter de la fibre ne servirait à rien, il faut des canaux (M2).
- **La fibre ne devient limitante qu'après une coupure.** En D2, le lien de secours L23, construit par M4 pour le seul trafic protégé, sature de 8 h à 24 h. C'est la seule duale de fibre utile des 7 scénarios, et c'est elle que reprend la rétroaction (section 6.4).
- **La latence bloque une seule station, S01, partout.** Son meilleur chemin dépasse la limite de 0,006 ms. μ est énorme (16 817) parce que l'écart est minuscule (chapitre 5.5). La recommandation est structurelle : raccourcir le chemin de S01 vers le cœur.

Côté énergie, λ vaut exactement le tarif du créneau en journée normale. Il monte à la pénalité de non-fourniture (50 DT/kWh) pendant la coupure de D3. Un kWh de batterie vaut alors 47,2 DT au lieu de 0,11 DT : **les batteries ne se justifient que sur les sites exposés aux coupures** (chapitre 5.6).

## 6.4 Rétroaction M5 → M3

### Principe

M3 dimensionne le backbone avec un coût de capacité $k_l$ par Gbps, sans connaître le revenu du trafic. M5 connaît ce revenu : $\pi_{lh}$ est le revenu gagné par Mbps de fibre en plus sur le lien $l$ au créneau $h$ d'une journée type. Un Gbps en plus sur $l$ vaut donc :

$$V_l = 1000 \cdot J \cdot \sum_h \pi_{lh} \quad \text{DT}$$

sur un horizon de $J$ jours (`config/settings.yaml`, `retroaction.jours_valorisation`, 365 par défaut). La rétroaction **retranche cette valeur au coût de capacité** et relance M3, M4 et M5 :

$$k_l \leftarrow k_l - V_l \qquad \text{pour chaque lien dont la duale } \pi \text{ est utile (section 6.2).}$$

Un $k_l$ négatif signifie que la capacité se rembourse d'elle-même : M3 l'installe jusqu'au plafond $U_l$. La boucle s'arrête quand plus aucune duale π n'est utile, ou après `iterations_max` = 2 itérations.

Pour chaque itération, la fonction `retroaction_m5_m3` enregistre :
- le **coût réel** de M3, recalculé avec les $k_l$ d'origine pour que la correction ne masque pas la dépense ;
- l'objectif de M5 ;
- les liens corrigés.

### Sur les scénarios prédéfinis : aucun effet

Sur S0 et P1 à P3, aucune duale π n'est utile : la boucle s'arrête dès l'itération 0, sans relancer de module. C'est le bon comportement. Le backbone de M3, dimensionné avec 20 % de marge, n'est jamais le goulot d'étranglement, et la rétroaction ne doit pas dépenser d'argent pour rien. Il en va de même avec $\theta = 0$ (section 6.2).

### Expérience : le backbone face à la coupure de L12

La fonction a besoin que M3 et M5 aient été résolus dans le même scénario. Or les scénarios de panne gèlent le réseau de S0 et ne relancent pas M3. Nous avons donc reproduit la situation de D2 dans un scénario de planification, R1 : chaîne complète sur les données de S0, avec la fibre L12 coupée dans M5. La question posée à la boucle est la suivante : **faut-il construire le backbone autrement si L12 risque d'être coupée ?**

| Itération | Lien corrigé | Coût réel de M3 (DT) | Objectif M5 (DT/jour) | Demande servie | Best effort écrêté | Duales π utiles |
|---|---|---|---|---|---|---|
| 0 (chaîne initiale) | — | 3 751 559 | −86 803 | 90,2 % | 5 851 Mbps | 1 (L23, Σπ = 1,2) |
| 1 | L23 : k = 6 000 → −431 944 | 3 820 909 | −85 886 | 94,5 % | 2 793 Mbps | 0 → arrêt |

En une itération, M3 **réorganise** le backbone autour du goulot d'étranglement, au lieu d'ajouter seulement de la capacité :
- **L23** (S05–A6), jusque-là simple lien de secours de M4, entre dans le backbone avec 10 Gbps dès la phase 1 ;
- **L12** (A6–C1), le lien exposé à la coupure, n'est plus utilisé ;
- **L22** reçoit 6,7 Gbps de plus pour reprendre le trafic de L12 ;
- **M4** recompose ses secours (L31, L37, L47, L55), puisque L23 fait désormais partie du réseau principal.

**Bilan.** Le coût réel du backbone augmente de **69 350 DT** (+1,8 %, actualisé). En échange, M5 regagne **917 DT par jour** de revenu et retrouve la demande servie de S0 (94,5 %). L'investissement est remboursé en **76 jours** de fonctionnement.

**Horizon de valorisation.** $J$ fixe à partir de combien de jours la situation justifie de reconstruire le réseau. Nous avons relancé l'expérience pour plusieurs valeurs :

| $J$ (jours) | 1 | 5 | 10 | 30 | 365 |
|---|---|---|---|---|---|
| $k_{L23}$ final (DT/Gbps) | 3 600 | −5 998 | −5 998 | −29 995 | −431 944 |
| Itérations | 2 (limite) | 2 | 1 | 1 | 1 |
| Backbone modifié | non | oui | oui | oui | oui |

Le basculement se produit dès que $k_{L23}$ devient négatif, soit environ 10 jours de valorisation cumulée. Avec $J = 5$, il faut deux itérations : la correction s'accumule d'une itération à l'autre. Avec $J = 1$, la boucle atteint sa limite sans rien changer. Le choix de $J$ est donc une **décision de l'opérateur** : combien de jours par an s'attend-il à vivre la situation que M5 a évaluée ?

### Limite : une duale est une valeur marginale

π n'est valable que dans sa plage de validité. Sur L23, en D2, la plage ne dépasse la capacité actuelle que de **36 à 269 Mbps** selon le créneau. Au-delà, un Mbps en plus ne rapporte plus 0,30 DT. La règle $k_l \leftarrow k_l - V_l$ applique pourtant cette valeur à chaque Gbps, et M3 installe 10 Gbps d'un coup.
- La valeur estimée par les duales est de 1,2 DT par Mbps et par jour, soit 12 000 DT par jour pour 10 Gbps.
- Le gain réel mesuré par M5 n'est que de 917 DT par jour.

La rétroaction donne donc la bonne **direction** (quel lien renforcer, et la structure qui en découle), mais elle **surestime** le gain. C'est pour cette raison que l'historique recalcule le coût réel de M3 et l'objectif réel de M5 à chaque itération : la décision finale se prend sur ces deux chiffres, ici 69 350 DT contre 917 DT par jour, et non sur la duale.

Pour corriger ce défaut, on pourrait plafonner la capacité valorisée à SARHSUp − capacité, ou approcher la courbe du revenu par morceaux à l'aide de plusieurs résolutions de M5. Ce sont des perspectives (chapitre 9).

## 6.5 Dans l'application

La page **Valeurs duales** a trois onglets :
- **Fibre, radio et latence (M5)** : nombre de ressources limitantes, carte (liens rouges si π est utile, stations orange si ν > 0, violettes si μ > 0), carte de chaleur de ν par station et par créneau, et tableau « À renforcer en priorité » avec la valeur en DT par jour et une recommandation ;
- **Énergie (M6)** : λ maximal, nombre de sites avec de l'énergie non fournie, carte de chaleur de λ par site et par créneau, λ moyen par créneau, et tableau « Batteries à agrandir en priorité » ;
- **Rétroaction M5 → M3** : l'utilisateur choisit le nombre d'itérations et l'horizon $J$, lance la boucle sur le scénario choisi et lit l'historique de la section 6.4. Si aucune duale π n'est utile, la page l'indique et ne relance rien. L'onglet n'est pas disponible pour un scénario de panne, puisque M3 n'y est pas résolu.

L'expérience R1, avec la coupure de L12 imposée à M5, se lance en Python (section 6.6), car la page ne permet pas de couper un lien dans un scénario de planification.

## 6.6 Reproduire

```python
from core.db import init_db
from core.pipeline import registre, retroaction_m5_m3
db = init_db()
p = {"M5": {"liens_coupes": ["L12"]}}                  # scénario R1 de la section 6.4
for nom in ("M1", "M2", "M3", "M4", "M5"):
    registre()[nom](db, "R1", p.get(nom)).executer()
historique = []
retroaction_m5_m3(db, "R1", params=p, historique=historique)   # J = 365 jours par défaut
for ligne in historique:
    print(ligne)
```
