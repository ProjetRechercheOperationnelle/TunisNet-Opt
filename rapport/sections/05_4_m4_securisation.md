# 5.4 M4 : sécurisation contre la coupure d'un lien (PLM)

*Rédaction : Membre 4. Code : `modules/m4_securisation/model.py`, onglet `app/onglets/m4.py`, tests `tests/test_m4.py`.*

## Problème

M3 construit le backbone le moins cher. Comme les coûts fixes pèsent 94 % du coût, ce réseau est presque un arbre : une seule fibre coupée peut isoler des stations. Sur la référence S0, la coupure du lien A6–C1 (L12) prive ainsi 5 stations de 3,8 Gbps de trafic protégé.

M4 renforce le réseau de M3 pour qu'il résiste à la coupure de **n'importe laquelle de ses fibres, une à la fois**. Il peut :
- **construire des liens de secours** parmi les candidats que M3 n'a pas retenus (coût fixe + coût par Gbps) ;
- **ajouter de la capacité** sur les liens existants ou de secours.

Il n'est pas obligé de tout protéger. Chaque Gbps de trafic qui ne passe plus pendant une coupure coûte une **pénalité** de 100 000 DT. M4 arbitre donc entre le prix d'un secours et le prix de la perte. Deux règles fixent ce qu'il faut protéger :
- une station **ordinaire** doit garder **70 %** de sa demande ;
- une station qui sert une **zone sensible** (hôpital, administration) doit en garder **100 %**, et sa protection est **obligatoire** dès qu'un chemin de secours existe.

C'est un problème de conception de réseau survivable, avec un flux de secours par scénario de coupure.

## Modèle

**Ensembles**

| Ensemble | Signification |
|---|---|
| $N$, $N_c$ | nœuds (stations ouvertes par M1 et nœuds du backbone, comme M3) ; nœuds cœur reliés au puits $\omega$ |
| $I'$, $I_s \subset I'$ | stations ouvertes ; stations qui servent une zone sensible (lu dans `out_m1`) |
| $L_0$ | liens actifs de M3 en dernière phase |
| $L_1$ | liens candidats non construits dont les deux extrémités sont dans $N$ |
| $A$ | arcs de $L_0 \cup L_1$ dans les deux sens ; $\delta^+(n)$, $\delta^-(n)$ arcs sortants et entrants |
| $\Phi = L_0$ | coupures étudiées : chaque lien actif, coupé seul |

En référence : 19 liens dans $L_0$ (donc 19 coupures), 26 dans $L_1$.

**Paramètres**

| Paramètre | Signification |
|---|---|
| $x_l$ | capacité installée par M3 en dernière phase (0 pour $l \in L_1$) |
| $F_l$, $k_l$, $U_l$ | coût fixe, coût par Gbps, capacité maximale du lien $l$ |
| $G_n$ | capacité de sortie du cœur $n$ (20 Gbps) |
| $dem_i$ | demande de la station $i$ en dernière phase (Gbps), croissance comprise |
| $p_i$ | part protégée : 1 si $i \in I_s$, 0,7 sinon |
| $M$ | pénalité par Gbps non protégé et par coupure (100 000 DT) |

**Variables**
- $b_l \in \{0,1\}$ : le lien de secours $l \in L_1$ est construit ;
- $e_l \ge 0$ : capacité ajoutée sur $l \in L_0 \cup L_1$ (Gbps) ;
- $g_{a\varphi} \ge 0$ : flux de secours sur l'arc $a$ quand $\varphi$ est coupé ;
- $s_{n\varphi} \ge 0$ : sortie du cœur $n$ vers $\omega$ pendant la coupure $\varphi$ ;
- $m_{i\varphi} \ge 0$ : trafic protégé de la station $i$ qui ne passe plus pendant la coupure $\varphi$.

$$
\min \; \sum_{l \in L_1} F_l\, b_l + \sum_{l \in L_0 \cup L_1} k_l\, e_l + M \sum_{\varphi \in \Phi} \sum_{i \in I'} m_{i\varphi}
$$

| Contrainte | Portée | Rôle |
|---|---|---|
| $\sum_{a \in \delta^+(n)} g_{a\varphi} - \sum_{a \in \delta^-(n)} g_{a\varphi} + s_{n\varphi} = p_n\, dem_n - m_{n\varphi}$ | $\forall n, \varphi$ | conservation : chaque station émet sa part protégée, moins ce qui est perdu ($s = 0$ hors du cœur, second membre nul hors des stations) |
| $s_{n\varphi} \le G_n$ | $\forall n \in N_c, \varphi$ | sortie du cœur |
| $g_{uv,\varphi} + g_{vu,\varphi} \le x_l + e_l$ | $\forall l \ne \varphi, \varphi$ | capacité en mode dégradé ; le lien coupé n'a pas de variable de flux |
| $e_l \le U_l - x_l$ | $\forall l \in L_0$ | plafond d'un lien existant |
| $e_l \le U_l\, b_l$ | $\forall l \in L_1$ | pas de capacité sur un secours non construit |
| $0 \le m_{i\varphi} \le p_i\, dem_i$ | $\forall i, \varphi$ | on ne perd pas plus que la part protégée |
| $m_{i\varphi} = 0$ | $i \in I_s$, $\varphi$ tel qu'un chemin $i \to N_c$ existe sans $\varphi$ | protection obligatoire des stations sensibles |

**Classe.** C'est un PLM : $b$ est binaire, tout le reste est continu.

**Choix de modélisation.**
- **Un flux de secours agrégé par coupure.** Tout le trafic va vers le même puits $\omega$ : un seul flot par coupure suffit, au lieu d'un flot par station. C'est ce qui garde le modèle à 2 000 variables.
- **La marge θ de M3 est consommée en mode dégradé.** Pendant une coupure, un lien peut être chargé à 100 % de $x_l + e_l$, et non plus à 80 %. La marge sert justement à absorber ce genre d'événement.
- **On sécurise la dernière phase de M3**, celle du réseau complet et de la plus forte demande.
- **Stations sensibles obligatoires, sauf impossibilité physique.** Avant de résoudre, un parcours en largeur sur $L_0 \cup L_1$ privé de $\varphi$ teste s'il reste un chemin entre la station et le cœur. Si non, aucun secours n'existe : la contrainte n'est pas posée et la station est simplement signalée. Sans cette règle, avec $M$ = 100 000 DT, M4 laissait sans secours les stations sensibles S12 et S21 : leur lien de secours coûtait plus cher que la pénalité.
- **Une station est « non protégeable »** dès que $m_{i\varphi} > 0$ pour au moins une coupure. M7 lit cette information dans `out_m4` et donne à ces stations un bonus de priorité de maintenance.
- **Comparaison « sans M4 ».** Les KPI comparent la solution au même calcul sur le réseau de M3 seul ($b = e = 0$, sans les contraintes d'obligation).

**Infaisabilité.** Sans station sensible, le modèle est toujours réalisable grâce à $m$. Avec elles, il ne peut être infaisable que par manque de capacité. Gurobi calcule alors un IIS, que `expliquer_iis` traduit, par exemple en ramenant la sortie des cœurs à 0,01 Gbps :

> M4 infaisable : impossible de protéger à 100 % le trafic des sites sensibles S05, S12, S21 pendant la coupure de L22, faute de capacité : la sortie du cœur (capa_sortie_gbps) est insuffisante. Augmenter cette capacité ou réduire part_protegee_sensible.

M4 est un module complémentaire : son échec n'arrête pas la chaîne.

## Taille et résolution

Sur S0, M4 compte **2 085 variables, dont 26 binaires, et 1 432 contraintes**. C'est au-dessus de la limite de 2 000 variables de la licence d'essai de Gurobi : M4 utilise la licence académique, et garde la formulation complète, sans réduire le nombre de coupures. Gurobi le résout à l'optimum en **0,2 s**.

La relaxation continue donne **371 461 DT**, contre 1 757 572 DT en entier : un écart d'intégralité de **78,9 %**. Comme pour M3, il vient des coûts fixes : en continu, on construit une fraction $e_l / U_l$ d'un lien de secours et on n'en paie qu'autant.

## Résultats

**Référence S0**

M4 construit **4 liens de secours** et ajoute **15,8 Gbps** de capacité.

| Poste | Coût (DT) |
|---|---|
| Liens de secours (4) | 935 800 |
| Capacité ajoutée (15,8 Gbps) | 94 876 |
| Pénalité du trafic non protégé | 726 896 |
| **Total** | **1 757 572** |

| Indicateur | Réseau de M3 seul | Après M4 |
|---|---|---|
| Coupures entièrement protégées | 0 / 19 | **9 / 19** |
| Trafic protégé acheminé, toutes coupures | 90,4 % | **97,0 %** |
| Pire coupure : trafic perdu | 3 764 Mbps (L12) | **960 Mbps** (L14) |
| Stations sensibles protégées | – | **3 / 3** |

Les quatre secours relient chacun **une station à un second nœud du réseau**. Comme dans M3, M4 réutilise les stations comme points de transit : aucun lien de backbone n'est construit.

| Secours | Coût fixe (DT) | Ce qu'il protège |
|---|---|---|
| L23 S05–A6 | 128 500 | la station sensible S05, et surtout **la coupure de L12** : A6 sort alors vers C1 par S05 (L23 puis L22, renforcé de 3,5 Gbps). Les 5 stations de A6 ne perdent plus rien. |
| L37 S12–C2 | 354 500 | la station sensible S12, et le trafic de A2 quand S10 est coupée (L32 ou L33) : A2 sort par S12 vers C2 (L36 renforcé de 2,2 Gbps) |
| L31 S09–C2 | 319 200 | S09, et le trafic de A3 quand le transit par S07 est coupé (L26 ou L27) |
| L55 S21–C1 | 133 600 | la station sensible S21 |

![Réseau sécurisé S0](../figures/m4_securisation_S0.png)

*Figure 5.5. Réseau S0 après M4. En orange, les liens de secours ; en bleu, la capacité ajoutée (Gbps). Les stations rouges restent non protégeables ; un contour noir signale une station sensible.*

**Les 10 coupures non protégées** sont toutes des liens de raccordement de stations « feuilles » (S01, S03, S04, S11, S13, S16, S17, S18, S22, S25). Chacune n'est touchée que par la coupure de son propre lien, et sa perte (0,35 à 0,96 Gbps) ne coûte que 35 200 à 96 000 DT de pénalité. Son second lien candidat coûte de 121 800 à 614 700 DT : M4 préfère payer la pénalité. C'est la logique voulue : en contrepartie, M7 donne à ces 10 stations un bonus de priorité de maintenance.

**Sensibilité à la pénalité** (S0, stations sensibles toujours obligatoires)

| Pénalité $M$ (DT/Gbps) | Secours | Coût des secours (DT) | Pénalité payée (DT) | Coupures protégées | Trafic acheminé | Stations non protégeables |
|---|---|---|---|---|---|---|
| **100 000 (référence)** | 4 | 1 030 676 | 726 896 | 9 / 19 | 97,0 % | 10 |
| 200 000 | 5 | 1 137 704 | 1 277 032 | 10 / 19 | 97,4 % | 9 |
| 300 000 | 6 | 1 302 109 | 1 721 498 | 11 / 19 | 97,7 % | 8 |
| 500 000 | 10 | 2 513 670 | 1 215 184 | 15 / 19 | 99,0 % | 4 |
| 1 000 000 | 14 | 4 149 883 | 351 706 | 18 / 19 | 99,9 % | 1 (S11) |
| 5 000 000 | 15 | 4 764 583 | 0 | 19 / 19 | 100 % | 0 |

- **La pénalité est un prix de la fiabilité.** Protéger 97 % du trafic coûte 1 M DT ; passer à 100 % en coûte 4,8 M DT, plus que tout le backbone de M3 (3,75 M DT). Les derniers pourcents sont les plus chers : chaque station feuille demande son propre lien.
- **Le seuil se situe vers 400 000 DT/Gbps.** En dessous, seules les stations de transit et les stations sensibles sont protégées ; au-dessus, M4 commence à doubler les raccordements des stations feuilles.
- **La part protégée des stations ordinaires** joue dans le même sens : à 50 %, M4 ne construit que 3 secours (1 456 484 DT au total) ; à 100 %, il en construit 5 (2 086 002 DT).

**Scénarios de planification** (chaîne M1 → M2 → M3 → M4)

| Scénario | Stations | Sensibles | Coupures | Secours | Coût des secours (DT) | Coupures protégées | Trafic acheminé (sans M4) | Non protégeables |
|---|---|---|---|---|---|---|---|---|
| S0 référence | 16 | 3 | 19 | 4 | 1 030 676 | 9 / 19 | 97,0 % (90,4 %) | 10 |
| P1 budget M1 −30 % | 13 | 3 | 15 | 3 | 694 576 | 6 / 15 | 95,7 % (88,7 %) | 9 |
| P2 coûts ×1,3 | 13 | 5 | 16 | 5 | 1 302 973 | 10 / 16 | 97,5 % (88,7 %) | 6 |
| P3 demande ×1,3 | 16 | 5 | 19 | 6 | 1 438 826 | 11 / 19 | 97,6 % (90,3 %) | 8 |

- **Le nombre de stations sensibles commande le coût.** En P2 et P3, M1 rattache des zones sensibles à 5 stations au lieu de 3 : M4 doit construire plus de secours, même quand les liens coûtent 30 % de plus (P2).
- **P3 rend la protection plus rentable.** Avec 30 % de trafic en plus, une coupure coûte plus cher en pénalité : M4 construit 6 secours et protège 11 coupures sur 19.
- **Dans tous les scénarios, M4 fait passer le trafic protégé acheminé d'environ 89 % à 96–98 %.**

## Validation

`tests/test_m4.py` vérifie automatiquement, sur le jeu `mini` après M1 et M3, que :
- le modèle se résout, et `out_m4` contient une ligne par lien et une par couple (coupure, station) ;
- aucune capacité ne dépasse $U_l$, et un secours non construit ne porte pas de capacité ;
- pour chaque coupure, le lien coupé ne porte rien, chaque flux respecte $x_l + e_l$, et tout le trafic protégé non perdu sort par le cœur ;
- la solution ne fait jamais moins bien que le réseau de M3 seul, et ne coûte jamais plus que la pénalité sans secours ;
- les stations sensibles sont protégées pour toutes les coupures qui laissent un chemin ;
- avec une pénalité énorme, toute station qui garde un chemin est protégée ; avec une pénalité nulle, M4 ne construit que ce qu'exigent les stations sensibles ;
- un manque de capacité pour une station sensible donne un statut `infaisable` avec un message clair ;
- lancer M4 sans M3 donne une erreur claire.

## Limites

- **Une seule coupure à la fois.** Deux fibres coupées en même temps (travaux sur une même tranchée) ne sont pas étudiées. Les ajouter multiplierait le nombre de scénarios par $|L_0|$.
- **Les nœuds ne tombent pas.** Une panne d'un nœud d'agrégation ou d'un cœur n'est pas modélisée ; elle couperait d'un coup tous ses liens.
- **Le réseau de M3 est figé.** M4 vient après M3 ; une conception conjointe (réseau + secours en un seul modèle) trouverait parfois un réseau un peu plus cher mais bien plus facile à protéger, par exemple en fermant un anneau d'agrégation.
- **Pas de latence en mode dégradé.** Un chemin de secours peut être plus long ; M5 ne vérifie la QoS que sur le réseau normal.
