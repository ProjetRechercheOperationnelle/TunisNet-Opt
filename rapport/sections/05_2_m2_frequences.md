# 5.2 M2 : allocation des fréquences avec coût fixe des canaux (PLM)

*Rédaction : Membre 2. Code : `modules/m2_frequences/model.py`, onglet `app/onglets/m2.py`, tests `tests/test_m2.py`.*

## Problème

M1 a choisi les stations à ouvrir et la demande que chacune doit écouler. M2 attribue à chaque station ouverte le nombre de canaux radio dont elle a besoin, parmi les $n$ canaux du spectre de l'opérateur. Chaque canal utilisé doit être activé, ce qui coûte une licence.

Deux stations proches ne peuvent pas émettre sur le même canal sans se brouiller :
- **en dessous de $d_h$** (interférence forte), le même canal et les canaux adjacents sont **interdits** ;
- **entre $d_h$ et $d_s$** (interférence modérée), partager un canal est **permis mais pénalisé**, d'autant plus que les stations sont proches.

Le problème est une coloration multiple de graphe avec coûts fixes. Le nombre de canaux obtenu par chaque station, multiplié par η × b, donne sa capacité radio. Elle plafonne le trafic de la station dans M5 et entre dans sa consommation électrique dans M6.

## Modèle

**Ensembles**

| Ensemble | Signification |
|---|---|
| $I'$ | stations ouvertes par M1 (table `demande` du scénario) |
| $C = \{1,\dots,n\}$ | canaux, ordonnés par fréquence |
| $E_h$ | paires de stations à moins de $d_h$ km |
| $E_s$ | paires de stations entre $d_h$ et $d_s$ km |

Le graphe d'interférence est construit avec networkx à partir des positions des stations ouvertes.

**Paramètres**

| Paramètre | Signification |
|---|---|
| $b$ | largeur d'un canal (20 MHz) |
| $\eta$ | efficacité spectrale (15 bit/s/Hz) ; un canal apporte $\eta b$ = 300 Mbps |
| $r_i = \lceil \text{demande}_i / (\eta b) \rceil$ | canaux requis par la station $i$ |
| $\text{besoin}_i = \max(1, \min(r_i, n_{max}))$ | canaux attribués à $i$ ($n_{max}$ = 4) |
| $f_c$ | coût de licence du canal $c$ (44 000 à 77 000 DT) |
| $g_{ik} = g \,(1 - d_{ik}/d_s)$ | poids d'un conflit modéré, décroissant avec la distance ($g$ = 20 000 DT) |

**Variables**
- $a_{ic} \in \{0,1\}$ : la station $i$ utilise le canal $c$ ;
- $v_c \in \{0,1\}$ : le canal $c$ est activé ;
- $s_{ikc} \ge 0$, continue : conflit modéré entre $i$ et $k$ sur le canal $c$.

$$
\min \; \sum_{c \in C} f_c v_c \;+\; \sum_{(i,k) \in E_s} \sum_{c \in C} g_{ik}\, s_{ikc}
$$

| Contrainte | Portée | Rôle |
|---|---|---|
| $\sum_c a_{ic} = \text{besoin}_i$ | $\forall i \in I'$ | chaque station reçoit ses canaux |
| $a_{ic} \le v_c$ | $\forall i, c$ | seul un canal activé peut être utilisé |
| $a_{ic} + a_{kc} \le 1$ | $\forall (i,k) \in E_h, c$ | même canal interdit entre stations proches |
| $a_{ic} + a_{k,c+1} \le 1$ et $a_{i,c+1} + a_{kc} \le 1$ | $\forall (i,k) \in E_h, c < n$ | canaux adjacents interdits entre stations proches |
| $s_{ikc} \ge a_{ic} + a_{kc} - 1$ | $\forall (i,k) \in E_s, c$ | $s$ vaut 1 si $i$ et $k$ partagent $c$ |

**Classe.** C'est un PLM : $a$ et $v$ sont binaires, $s$ est continue. $s$ n'a pas besoin d'être entière : elle est minimisée et bornée en dessous par une expression qui vaut 0 ou 1, donc elle prend d'elle-même la valeur 0 ou 1 à l'optimum.

**Choix de modélisation.**
- **Pas de bris de symétrie entre canaux.** Les canaux ne sont pas interchangeables : leurs coûts diffèrent et la contrainte de canal adjacent dépend de leur ordre. Une contrainte du type « utiliser les canaux dans l'ordre » couperait des solutions optimales.
- **Au moins un canal par station ouverte**, même si sa demande est nulle : une station doit émettre pour couvrir sa zone.
- **Demande au-delà de $n_{max}$ canaux.** Une station qui en aurait besoin est plafonnée à $n_{max}$. Elle est comptée dans un indicateur (« stations plafonnées »), et M5 écrêtera son trafic excédentaire.

**Infaisabilité.** M2 fait partie de la chaîne principale : s'il est infaisable, la chaîne s'arrête. Gurobi calcule alors un ensemble irréductible de contraintes incompatibles (IIS), que M2 traduit en message clair. Avec $d_h$ = 5 km :

> M2 infaisable : 8 canaux ne suffisent pas pour séparer les stations proches (< 5 km) S17, S21 ; canaux requis (S17 : 4, S21 : 4), chaque paire de voisines exigeant des canaux différents et non adjacents. Ajouter des canaux, réduire d_h ou réduire la demande de ces stations dans M1.

En effet, deux voisines qui demandent 4 canaux chacune occupent 4 + 1 + 4 = 9 canaux, en comptant le canal de garde entre elles, alors que le spectre n'en a que 8. Un autre message couvre le cas d'une station qui demande plus de canaux qu'il n'en existe.

## Taille et résolution

Sur le scénario de référence S0 (16 stations ouvertes, 8 canaux), M2 compte **216 variables, dont 136 binaires, et 224 contraintes**. Il est résolu à l'optimum en **0,02 s**.

La relaxation continue donne une borne de 230 722 DT, contre 330 557 DT pour la solution entière, soit un écart d'intégralité de 30 %. Cet écart s'explique : en continu, on peut activer une fraction de canal et répartir les attributions pour éviter les conflits.

## Résultats

**Référence S0** (d_h = 3 km, d_s = 5,5 km, g = 20 000 DT)
- Aucune paire de stations ouvertes n'est à moins de 3 km : les interdictions ne servent pas. M1 a ouvert des sites bien répartis, parmi lesquels le générateur avait limité les paires proches.
- 10 paires sont en interférence modérée.
- M2 n'active que les **4 canaux les moins chers** (c3, c6, c7, c8), pour 194 000 DT de licences. Il accepte **30 conflits modérés**, pour une pénalité de 136 557 DT.
- Toutes les stations reçoivent leurs canaux requis (3,25 en moyenne), soit 15 600 Mbps de capacité radio pour 14 284 Mbps de demande. Aucune station n'est plafonnée.

Ce compromis est rationnel. Un conflit à 3 km ou plus pèse au plus 20 000 × (1 − 3/5,5) ≈ 9 100 DT, alors qu'un canal supplémentaire coûte au moins 64 000 DT. Partager un canal revient moins cher que d'en acheter un autre.

![Graphe d'interférence](../figures/m2_graphe_interference.png)

*Figure 5.3. Stations ouvertes en S0 et canaux attribués : la couleur indique le nombre de canaux, les numéros listent les canaux. En rouge, paires à moins de d_h, qui reçoivent des canaux séparés et non adjacents. En orange, paires qui partagent au moins un canal (conflit modéré). À gauche, paramètres de référence ; à droite, d_h = 4 km et d_s = 6 km.*

**Sensibilité aux distances d'interférence** (S0, g = 20 000 DT)

| d_h / d_s (km) | Paires interdites | Paires modérées | Canaux activés | Licences (DT) | Conflits résiduels | Objectif (DT) |
|---|---|---|---|---|---|---|
| 3 / 5,5 (référence) | 0 | 10 | 4 | 194 000 | 30 | 330 557 |
| 3,5 / 5,5 | 0 | 10 | 4 | 194 000 | 30 | 330 557 |
| 4 / 6 | 5 | 5 | 7 | 401 000 | 6 | 428 321 |
| 4,5 / 7 | 7 | 10 | 7 | 401 000 | 12 | 449 970 |
| 5 / 7 | 9 | 8 | — | — | — | **infaisable** |

Dès que des paires deviennent interdites (d_h = 4 km), M2 doit séparer leurs canaux, avec un canal de garde. Il active 7 canaux au lieu de 4, et le coût des licences double. À partir de 5 km, le spectre de 8 canaux ne suffit plus.

M2 est donc le premier module où la **densité du réseau choisie par M1** a un coût caché. Ouvrir deux sites trop proches pour couvrir plus d'abonnés peut rendre l'allocation de fréquences très chère, voire impossible.

**Sensibilité au poids des conflits** (S0, distances de référence)

| g (DT) | Canaux activés | Licences (DT) | Conflits résiduels | Pénalité (DT) |
|---|---|---|---|---|
| 20 000 (référence) | 4 | 194 000 | 30 | 136 557 |
| 50 000 | 7 | 401 000 | 6 | 47 238 |
| 100 000 | 7 | 401 000 | 6 | 94 476 |
| 200 000 | 8 | 478 000 | 3 | 106 731 |

Plus les conflits coûtent cher, plus M2 achète de canaux pour les éviter. Même avec les 8 canaux, il reste 3 conflits : avec 3 ou 4 canaux par station et seulement 8 canaux au total, des voisines modérées partagent forcément au moins un canal. g représente la qualité de service que l'opérateur veut garantir. Il se règle dans l'onglet M2.

## Validation

`tests/test_m2.py` vérifie automatiquement sur le jeu `mini`, après M1, que :
- le modèle se résout ;
- chaque station reçoit exactement $\max(1, \min(r_i, n_{max}))$ canaux et la capacité radio correspondante ;
- deux stations à moins de $d_h$ n'ont ni canal commun ni canaux adjacents ;
- l'objectif est égal au coût des licences activées plus la pénalité des conflits réellement présents dans la solution ;
- un spectre réduit à 3 canaux donne un statut `infaisable` avec une explication ;
- lancer M2 sans avoir résolu M1 donne une erreur claire (« lancer M1 d'abord »).

## Limites

- **Interférence.** Elle est modélisée par paires et par seuils de distance, sans calcul de propagation ni cumul des brouillages de plusieurs voisines.
- **Canaux identiques.** Tous les canaux ont la même largeur, et le besoin d'une station est fixé par M1. Une version plus riche laisserait M2 attribuer moins de canaux que requis, avec une pénalité.
- **Pas de retour vers M1.** Si M2 est infaisable ou très coûteux, il faudrait relancer M1 en interdisant les paires de sites trop proches. Cette boucle n'est pas automatisée.
