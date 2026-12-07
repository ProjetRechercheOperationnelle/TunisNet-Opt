# 5.3 M3 : backbone fibre sur deux phases (PLM)

*Rédaction : Membre 3. Code : `modules/m3_backbone/model.py`, onglet `app/onglets/m3.py`, tests `tests/test_m3.py`.*

## Problème

Les stations ouvertes par M1 doivent être raccordées en fibre au cœur du réseau. Le cœur envoie le trafic vers Internet. Le réseau compte :
- **2 nœuds cœur**, C1 et C2, d'une capacité de sortie de 20 Gbps chacun ;
- **6 nœuds d'agrégation**, A1 à A6, en anneau autour de Tunis ;
- **63 liens candidats** :
  - 13 entre nœuds du backbone, de 100 Gbps chacun ;
  - 50 entre stations et backbone, de 10 Gbps chacun, avec 2 candidats par station.

M3 choisit les liens à construire et la capacité à installer sur chacun. Il planifie sur **deux phases** :
- la **phase 1** est le déploiement initial ;
- la **phase 2** est une extension trois ans plus tard, où la demande est multipliée par 1,35.

Le but est d'acheminer toute la demande au moindre coût actualisé. La décision est irréversible : un lien construit le reste, et une capacité installée ne diminue pas.

Le coût d'un lien comprend :
- un **coût fixe** de génie civil, de 61 500 à 1 014 600 DT, proportionnel à la longueur ;
- un **coût par Gbps installé** (4 000 ou 6 000 DT) ;
- un **coût d'exploitation** de 100 DT par Gbps acheminé et par phase.

C'est un problème de conception de réseau multi-période avec coûts fixes.

## Modèle

**Ensembles**

| Ensemble | Signification |
|---|---|
| $N$ | nœuds : stations ouvertes par M1 (table `demande`), nœuds d'agrégation, nœuds cœur |
| $N_c \subset N$ | nœuds cœur, reliés à un puits fictif $\omega$ (Internet) |
| $N_a \subset N$ | nœuds d'agrégation |
| $L$ | liens candidats non orientés dont les deux extrémités sont dans $N$ ; $\delta(n)$ : liens incidents à $n$ |
| $A$ | arcs : chaque lien dans les deux sens ; $\delta^+(n)$, $\delta^-(n)$ : arcs sortants et entrants |
| $T = \{1, 2\}$ | phases de planification (table `periodes`) |

Les liens qui touchent une station non ouverte par M1 sont retirés. En référence, il reste 45 liens et 24 nœuds.

**Paramètres**

| Paramètre | Signification |
|---|---|
| $F_l$, $k_l$, $U_l$ | coût fixe, coût par Gbps installé, capacité maximale du lien $l$ |
| $e$ | coût d'exploitation par Gbps acheminé et par phase (100 DT) |
| $\beta_t$ | facteur d'actualisation (1 en phase 1, 0,794 en phase 2) |
| $dem_{it} = \text{demande}_i \times \gamma_t$ | demande de la station $i$ (Gbps), avec $\gamma_t$ la croissance (1 puis 1,35) |
| $G_n$ | capacité de sortie du nœud cœur $n$ (20 Gbps) |
| $\theta$ | marge de sécurité (20 %) : un lien n'est chargé qu'à $1 - \theta$ de sa capacité |

**Variables**
- $y_{lt} \in \{0,1\}$ : le lien $l$ est actif en phase $t$ ;
- $o_{nt} \in \{0,1\}$ : le nœud d'agrégation $n$ est utilisé en phase $t$ ;
- $x_{lt} \ge 0$, continue : capacité installée (Gbps) ;
- $f_{at} \ge 0$, continue : flux sur l'arc $a$ ;
- $g_{nt} \ge 0$, continue : flux du cœur $n$ vers $\omega$.

On pose $y_{l0} = x_{l0} = 0$.

$$
\min \; \sum_{t \in T} \beta_t \Big[ \sum_{l \in L} F_l \,(y_{lt} - y_{l,t-1}) + \sum_{l \in L} k_l \,(x_{lt} - x_{l,t-1}) + \sum_{a \in A} e \, f_{at} \Big]
$$

| Contrainte | Portée | Rôle |
|---|---|---|
| $\sum_{a \in \delta^+(n)} f_{at} - \sum_{a \in \delta^-(n)} f_{at} + g_{nt} = dem_{nt}$ | $\forall n, t$ | conservation : une station émet sa demande, un nœud de transit n'émet rien ($g_{nt} = 0$ hors du cœur) |
| $\sum_{n \in N_c} g_{nt} = \sum_i dem_{it}$ | $\forall t$ | toute la demande arrive au puits $\omega$ |
| $g_{nt} \le G_n$ | $\forall n \in N_c, t$ | capacité de sortie du cœur |
| $f_{uv,t} + f_{vu,t} \le (1 - \theta)\, x_{lt}$ | $\forall l = \{u,v\}, t$ | marge de capacité |
| $x_{lt} \le U_l\, y_{lt}$ | $\forall l, t$ | on n'installe de capacité que sur un lien construit |
| $y_{lt} \ge y_{l,t-1}$ et $x_{lt} \ge x_{l,t-1}$ | $\forall l, t = 2$ | irréversibilité |
| $y_{lt} \le o_{nt}$ | $\forall n \in N_a, l \in \delta(n), t$ | un lien actif rend son nœud d'agrégation « utilisé » |
| $\sum_{l \in \delta(n)} y_{lt} \ge 2\, o_{nt}$ | $\forall n \in N_a, t$ | un nœud d'agrégation utilisé a au moins deux liens |

**Classe.** C'est un PLM : $y$ et $o$ sont binaires ; $x$, $f$ et $g$ sont continues. Avec $y_{lt} - y_{l,t-1}$ dans l'objectif, on ne paie le coût fixe que la phase où le lien est construit. L'irréversibilité garantit que cette différence vaut 0 ou 1.

**Choix de modélisation.**
- **Deux liens par nœud d'agrégation utilisé.** Un nœud d'agrégation ne sert jamais de cul-de-sac. Un nœud inutilisé n'impose aucun lien, ce qui évite de construire des fibres inutiles.
- **Les stations peuvent servir de transit**, comme le prévoit le modèle de la spécification. Une fibre qui passe par une station peut porter le trafic d'autres nœuds.
- **La demande vient de M1** (table `demande`, la même que celle de M5). Lancer M3 sans avoir résolu M1 donne un message clair.
- **Rétroaction M5 → M3.** Le coût $k_l$ peut être remplacé lien par lien via le paramètre `cout_capa`. C'est par ce paramètre que passera la rétroaction de M5 (chapitre 6).

**Infaisabilité.** M3 fait partie de la chaîne principale : s'il est infaisable, la chaîne s'arrête. Gurobi calcule alors un IIS, que `expliquer_iis` traduit dans l'un de ces cas :

> M3 infaisable : en phase 2, la demande à acheminer (17.12 Gbps) dépasse la capacité de sortie des nœuds cœur (16.00 Gbps, C1, C2). Augmenter capa_sortie_gbps ou réduire la demande dans M1.

C'est le message obtenu en ramenant la sortie des deux cœurs à 8 Gbps. Les deux autres cas :

> M3 infaisable : S21 n'a plus aucun lien candidat vers le backbone (liens interdits ou absents de liens_candidats).

> M3 infaisable : les liens candidats ne peuvent pas acheminer la demande de *station : demande en phase 2, au plus (1 − θ)·ΣU sur ses liens*, marge θ comprise.

## Taille et résolution

Sur la référence S0 (16 stations ouvertes, 45 liens utilisables, 2 phases), M3 compte **376 variables, dont 102 binaires, et 408 contraintes**. Gurobi le résout à l'optimum en **0,3 s**, loin de la limite de 2 000 variables de la licence d'essai.

La relaxation continue donne une borne de **579 979 DT**, contre 3 751 559 DT pour la solution entière. L'écart d'intégralité est donc de **84,5 %**. C'est typique des problèmes de réseau à coûts fixes :
- en continu, il suffit de « construire » $y_{lt} = x_{lt} / U_l$ d'un lien ;
- pour une station de 1 Gbps sur un lien de 10 Gbps, on ne paie alors qu'un dixième du coût fixe.

La borne PL est donc faible, mais Gurobi referme l'écart par ses coupes et son branchement, en une fraction de seconde à cette taille.

## Résultats

**Référence S0** (θ = 20 %, demande de M1 : 12,7 Gbps en phase 1, 17,1 Gbps en phase 2)

M3 construit **19 liens dès la phase 1**, soit **130 km de fibre**, et n'en ajoute aucun en phase 2. Ces liens se répartissent ainsi :
- 16 raccordent les stations ;
- 2 servent de transit ;
- 1 seul est un lien de backbone : A6–C1, le plus chargé (5,4 Gbps).

En phase 2, il augmente seulement les capacités, de **29,4 à 39,7 Gbps** au total. Ce choix est rationnel :
- toutes les stations existent dès la phase 1, et chacune doit déjà être raccordée ;
- en phase 2, il suffit d'élargir ces liens, au coût de capacité actualisé, bien plus faible que celui d'un nouveau lien.

| Poste | Coût actualisé (DT) | Part |
|---|---|---|
| Coûts fixes des liens | 3 534 200 | 94,2 % |
| Capacité installée | 212 491 | 5,7 % |
| Exploitation | 4 868 | 0,1 % |
| **Total** | **3 751 559** | |

Les coûts fixes représentent l'essentiel du coût. M3 cherche donc d'abord le **réseau le plus court possible**, presque un arbre, et non le plus direct.
- **Agrégation.** Seuls 3 nœuds d'agrégation sur 6 sont utilisés : A2, A3 et A6.
- **Station de transit.** Le trafic de A2 (3,3 Gbps) sort par la station S10 : S10 est reliée à A2 (L32) et à C1 (L33). Ce chemin réutilise le lien que S10 doit de toute façon avoir. Il coûte moins cher que le lien direct A2–C1 (447 100 DT). De même, le trafic de A3 sort vers C2 par la station S07.
- **Sortie du cœur.** Elle est utilisée à 42,8 % en phase 2 : C1 porte 12,3 Gbps et C2 4,8 Gbps.
- **Capacité installée.** Elle est exactement égale à flux / (1 − θ), soit une utilisation de 80 % sur chaque lien. Il n'y a aucune raison de payer de la capacité inutile, puisqu'elle s'achète au Gbps.

![Backbone S0](../figures/m3_backbone_S0.png)

*Figure 5.4. Backbone retenu pour S0 en phase 2. L'épaisseur et le nombre bleu donnent la capacité installée (Gbps). Les pointillés sont les liens candidats non construits.*

**Sensibilité** (S0)

| Variante | Coût actualisé (DT) | Écart | Liens actifs | Fibre (km) | Capacité phase 2 (Gbps) |
|---|---|---|---|---|---|
| Référence (θ = 20 %, e = 100 DT) | 3 751 559 | | 19 | 130,0 | 39,7 |
| θ = 0 | 3 709 061 | −1,1 % | 19 | 130,0 | 31,7 |
| θ = 40 % | 3 822 389 | +1,9 % | 19 | 130,0 | 52,9 |
| e = 2 000 DT par Gbps | 3 844 056 | +2,5 % | 19 | 130,0 | 39,7 |
| Lien A6–C1 (L12) interdit | 3 774 071 | +0,6 % | 19 | 129,5 | 43,2 |
| Lien S10–C1 (L33) interdit | 3 772 531 | +0,6 % | 19 | 130,4 | 41,6 |

- **La marge θ ne change pas la topologie.** Elle ne modifie que la capacité à acheter, donc moins de 2 % du coût.
- **Le coût d'exploitation e pèse peu**, même multiplié par 20 : les flux restent de quelques Gbps.
- **Retirer le lien le plus chargé ne coûte que 0,6 %.** Le réseau candidat a des chemins de rechange presque aussi courts. En revanche, dans la solution retenue, une coupure de L12 isolerait A6 et ses 5 stations. Protéger contre ce cas est le rôle de M4.

**Scénarios de planification** (chaîne M1 → M2 → M3)

| Scénario | Stations ouvertes | Demande phase 2 (Gbps) | Liens | Fibre (km) | Capacité phase 2 (Gbps) | Coût M3 (DT) |
|---|---|---|---|---|---|---|
| S0 référence | 16 | 17,1 | 19 | 130,0 | 39,7 | 3 751 559 |
| P1 budget M1 −30 % | 13 | 14,5 | 15 | 98,0 | 31,4 | 2 843 933 |
| P2 coûts ×1,3 | 13 | 15,3 | 16 | 113,2 | 35,6 | 4 244 642 |
| P3 demande ×1,3, croissance ×1,2 | 16 | 22,9 | 19 | 126,7 | 54,0 | 3 741 112 |

- **P1 et P2 réduisent le réseau.** M1 ouvre moins de stations, et il faut donc moins de raccordements. P2 coûte quand même 13 % de plus que S0, car chaque lien est 30 % plus cher.
- **P3 coûte un peu moins que S0, avec 33 % de trafic en plus.** M1 ouvre la station S06 à la place de S11. Le raccordement est alors plus court : 126,7 km au lieu de 130. Ce gain compense les 14,3 Gbps de capacité supplémentaires.

Le coût du backbone dépend donc d'abord des **stations choisies par M1**, et peu du volume de trafic. Un M1 qui tiendrait compte du coût de raccordement ferait mieux. C'est une piste d'intégration.

## Validation

`tests/test_m3.py` vérifie automatiquement, sur le jeu `mini` après M1, que :
- le modèle se résout ;
- chaque flux respecte la marge, $f \le (1 - \theta) x$, et chaque capacité le plafond, $x \le U y$ ;
- un lien actif en phase 1 l'est encore en phase 2, avec une capacité au moins égale ;
- toute la demande de chaque phase sort par le cœur, dans la limite de $G_n$ ;
- tout nœud d'agrégation utilisé a au moins deux liens actifs ;
- une sortie du cœur trop faible et une station sans lien donnent un statut `infaisable` avec un message clair ;
- lancer M3 sans M1 donne une erreur claire.

## Limites

- **Pas de protection contre une coupure.** Le réseau optimal est presque un arbre : une coupure de fibre isole des stations. C'est voulu, la protection relève de M4, qui lit `out_m3`.
- **Capacité continue.** En réalité, elle s'achète par paliers (1, 10, 100 Gbps). Des variables entières de modules rendraient le modèle plus réaliste, mais plus lourd.
- **Pas d'intégration avec M1.** Les stations sont fixées par M1 avant M3, sans tenir compte de leur coût de raccordement. Une optimisation conjointe M1 + M3 éviterait d'ouvrir des stations isolées et chères à raccorder.
- **Relaxation faible.** Des inégalités valides, comme $x_{lt} \ge dem_{it} / (1 - \theta) \cdot y_{lt}$ sur le lien unique d'une station feuille, renforceraient la borne PL. Ce serait utile pour des instances bien plus grandes.
