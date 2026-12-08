# 5.5 M5 : routage avec QoS et revenu (PL)

*Rédaction : Membre 5. Code : `modules/m5_routage/model.py`, onglet `app/onglets/m5.py`, tests `tests/test_m5.py`.*

## Problème

Le réseau est construit : stations (M1), canaux radio (M2), fibre (M3), secours (M4). M5 décide **comment l'exploiter** : par où passe le trafic de chaque station pour sortir vers Internet, à chaque créneau de la journée, et quelle part écrêter quand une ressource manque.

Le trafic est réparti en **deux classes** :
- **critique** (20 % du trafic, 0,9 DT par Mbps servi) : sa latence moyenne ne doit pas dépasser **0,45 ms** jusqu'au cœur ; chaque Mbps critique écrêté coûte en plus une **pénalité de 100 DT** ;
- **best effort** (80 %, 0,3 DT par Mbps) : sans garantie.

La journée compte 6 créneaux de 4 h, avec une demande de 25 % (nuit) à 100 % (20h–24h) du pic. M5 maximise le revenu du trafic servi, moins les pénalités. C'est un **multiflot** : un flot par station, par classe et par créneau.

**Demande routée.** M5 travaille sur le réseau de la dernière phase de M3, celui de l'an 3. Il route donc la **demande de la phase 2**, multipliée par 1,35, comme M3 et M4. Le paramètre `phase` permet de router la demande d'aujourd'hui (phase 1).

## Modèle

**Ensembles**

| Ensemble | Signification |
|---|---|
| $I'$ | stations ouvertes par M1 (table `demande`) |
| $N$, $N_c$ | nœuds (stations + backbone) ; nœuds cœur, reliés au puits $\omega$ |
| $L$ | liens actifs de M3 en dernière phase, plus les secours construits par M4, moins les liens coupés (scénario D2) |
| $A$ | arcs : chaque lien dans les deux sens ; $\delta^+(n)$, $\delta^-(n)$ arcs sortants et entrants |
| $Q = \{crit, be\}$, $H$ | classes de trafic ; créneaux (6) |

**Paramètres**

| Paramètre | Signification |
|---|---|
| $d_{iqh} = \text{dem}_i \cdot \gamma \cdot part_q \cdot \varphi_h$ | demande (Mbps) de la station $i$, classe $q$, créneau $h$ ; $\gamma$ = 1,35 en phase 2 |
| $cap_l$ | capacité du lien : installée par M3 + ajoutée par M4 (Mbps) |
| $Rad_i$ | capacité radio de la station, issue des canaux de M2 (Mbps) |
| $G_n$ | sortie du cœur $n$ (20 000 Mbps) |
| $lat_l$, $L_{max}$ | latence du lien (0,11 à 0,17 ms) ; latence maximale du critique (0,45 ms) |
| $\rho_q$, $M$, $\kappa$ | revenu par Mbps (0,9 / 0,3) ; pénalité du critique écrêté (100) ; poids de la latence (0,0001) |

**Variables** (toutes continues, $\ge 0$)
- $f_{aiqh}$ : flux de la station $i$, classe $q$, créneau $h$, sur l'arc $a$ ;
- $s_{niqh}$ : la part de ce flux qui sort par le cœur $n$ ;
- $v_{iqh}$ : trafic écrêté.

$$
\max \; \sum_{i,q,h} \rho_q\,(d_{iqh} - v_{iqh}) \; - \; M \sum_{i,h} v_{i,crit,h} \; - \; \kappa \sum_{a,i,q,h} lat_a\, f_{aiqh}
$$

| Contrainte | Portée | Duale | Rôle |
|---|---|---|---|
| $\sum_{a \in \delta^+(n)} f_{aiqh} - \sum_{a \in \delta^-(n)} f_{aiqh} + s_{niqh} = (d_{iqh} - v_{iqh})\,\mathbb{1}[n = i]$ | $\forall n, i, q, h$ | | conservation : le trafic servi de $i$ part de $i$ et sort par le cœur ($s = 0$ hors du cœur) |
| $\sum_{i,q} (f_{uv,iqh} + f_{vu,iqh}) \le cap_l$ | $\forall l, h$ | $\pi_{lh}$ | capacité de la fibre |
| $\sum_q (d_{iqh} - v_{iqh}) \le Rad_i$ | $\forall i, h$ | $\nu_{ih}$ | capacité radio de la station |
| $\sum_a lat_a\, f_{a,i,crit,h} \le L_{max}\,(d_{i,crit,h} - v_{i,crit,h})$ | $\forall i, h$ | $\mu_{ih}$ | QoS : latence moyenne du critique de $i$ |
| $\sum_{i,q} s_{niqh} \le G_n$ | $\forall n \in N_c, h$ | | sortie du cœur |
| $v_{iqh} \le d_{iqh}$ | $\forall i, q, h$ | | on n'écrête pas plus que la demande |

**Classe.** C'est un **PL** : toutes les variables sont continues. Les valeurs duales $\pi$, $\nu$, $\mu$ sont donc lues directement après la résolution (`Constr.Pi`), avec leur plage de validité (`SARHSLow`, `SARHSUp`), et écrites dans `out_m5`.

**Choix de modélisation.**
- **Un flot par station.** Il permet d'écrire la QoS station par station : la contrainte $\mu$ borne la latence moyenne du trafic critique de chaque station, pondérée par le débit de ses chemins. Un flot agrégé par classe serait plus petit, mais ne garantirait la latence qu'en moyenne sur tout le réseau.
- **Le terme $\kappa$** est minuscule : il ne change pas le revenu, il départage seulement deux routages de même revenu en faveur des chemins les plus courts.
- **Les liens utilisent toute leur capacité.** La marge θ de M3 est une marge de conception ; en exploitation, un lien peut être chargé à 100 %.
- **Le modèle est toujours réalisable** ($v = d$ convient). Une station isolée (D2) voit simplement tout son trafic écrêté. M5 appartient à la chaîne principale, mais ne peut pas l'arrêter pour infaisabilité.
- **Scénarios de panne.** Le réseau est gelé : M5 lit M2, M3 et M4 dans le scénario de référence (`base_scenario_id`), et la demande dans le scénario de panne (écrite par M1 en mode exploitation).

## Taille et résolution

Sur S0 : 16 stations, 23 liens (19 de M3 et 4 secours de M4), 2 classes, 6 créneaux. M5 compte **9 408 variables et 4 950 contraintes**, bien au-delà des 2 000 de la licence d'essai : M5 utilise la licence académique, et garde le multiflot complet. Gurobi le résout en **0,04 s**.

## Résultats

**Référence S0** (demande de la phase 2)

| Indicateur | Valeur |
|---|---|
| Demande servie | **94,5 %** |
| Trafic critique servi | 92,0 % (1 139 Mbps·créneau écrêtés, tous à S01) |
| Best effort écrêté | 2 793 Mbps·créneau, sur 13 stations |
| Charge maximale d'un lien | 80 % (L34, à 20h–24h) |
| Revenu du trafic servi | 27 985 DT |
| Pénalité du critique écrêté | 113 870 DT |

Trois ressources peuvent limiter le trafic. Les duales disent laquelle limite vraiment.

**1. La fibre ne limite jamais : π = 0 partout.** M3 a dimensionné chaque lien pour la demande de la phase 2 avec une marge de 20 % : au pic, aucun lien ne dépasse 80 %. Un Mbps de fibre en plus ne rapporterait rien. Conséquence directe : la **rétroaction M5 → M3**, qui corrige le coût de capacité $k_l$ avec $\pi$, ne changerait rien sur ces données.

**2. La radio limite 13 stations sur 16 : ν = 0,3 DT/Mbps.** M2 a choisi les canaux pour la demande d'aujourd'hui (au plus 99 % de la capacité radio en phase 1). Avec 35 % de trafic en plus, la radio sature d'abord au pic du soir, puis de plus en plus tôt :

| Créneau | 00h–04h | 04h–08h | 08h–12h | 12h–16h | 16h–20h | 20h–24h |
|---|---|---|---|---|---|---|
| Stations limitées par la radio | 0 | 0 | 1 | 3 | 8 | 13 |

$\nu$ vaut exactement 0,3 DT/Mbps, le revenu du best effort : quand la radio sature, M5 écrête **d'abord le best effort**, moins rentable, et protège le critique. Les plus touchées sont S18 (670 Mbps·créneau), S07 (542) et S13 (395), dont la demande dépasse déjà 95 % de leur capacité radio aujourd'hui. **Il faudra des canaux de plus dans M2** pour l'an 3 : c'est le message de $\nu$.

**3. La latence bloque S01 : μ = 16 817.** Le meilleur chemin de S01 vers le cœur (S01 → A2 → S10 → C1, ou S01 → A2 → S12 → C2) cumule **0,456 ms**, pour une limite de 0,45. Son trafic critique ne peut pas être servi du tout : il est entièrement écrêté, ce qui coûte toute la pénalité (113 870 DT). M3 et M4 ne regardent pas la latence : M3 a choisi pour A2 une sortie par la station de transit S10, moins chère mais plus longue.

La duale $\mu$ est énorme parce que l'écart est minuscule : relâcher la contrainte d'une unité (1 Mbps·ms) permettrait de servir $1 / 0{,}006 \approx 167$ Mbps critiques de plus, soit 167 × 100,9 DT. La sensibilité le confirme :

| $L_{max}$ (ms) | Critique servi | Stations bloquées par la latence | Objectif (DT) |
|---|---|---|---|
| 0,40 | 83,6 % | 3 (S01, S11, S22) | −205 888 |
| **0,45 (référence)** | **92,0 %** | **1 (S01)** | **−85 886** |
| 0,456 | 100 % | 0 | +28 926 |
| 0,50 | 100 % | 0 | +28 926 |

**Six microsecondes de tolérance en plus font gagner 114 812 DT.** Côté réseau, le lien direct A2–C1 (L08, 447 100 DT), que M3 a écarté, ramènerait S01 à 0,344 ms : c'est une piste pour ajouter la latence dans M3.

![Charge des liens S0](../figures/m5_charge_S0.png)

*Figure 5.6. Réseau S0 au créneau 20h–24h. Couleur et épaisseur : charge des liens. Stations : en rouge, une partie du trafic est écrêtée ; S01 est bloquée par la latence, les autres par la radio.*

**Demande d'aujourd'hui (phase 1).** Avec la demande actuelle, la radio suffit partout : 98,4 % de la demande est servie, aucun best effort n'est écrêté, et la charge maximale d'un lien tombe à 59 %. Seule la latence de S01 reste limitante.

**Scénarios**

| Scénario | Demande servie | Critique servi | Best effort écrêté (Mbps·créneau) | Charge max. | Liens saturés | Stations limitées par la radio |
|---|---|---|---|---|---|---|
| S0 référence | 94,5 % | 92,0 % | 2 793 | 80 % | 0 | 13 |
| P1 budget M1 −30 % | 95,7 % | 90,5 % | 1 462 | 80 % | 0 | 10 |
| P2 coûts ×1,3 | 93,9 % | 91,0 % | 2 728 | 77 % | 0 | 12 |
| P3 demande ×1,3 | 84,3 % | 93,3 % | 13 642 | 64 % | 0 | 16 |
| D1 panne de S09 | 93,2 % | 91,4 % | 3 389 | 80 % | 0 | 11 |
| D2 coupure de L12 | 90,2 % | 92,0 % | 5 851 | 100 % | 1 (L23) | 10 |

- **S01 est bloquée dans tous les scénarios** : M1 l'ouvre toujours, et M3 lui donne toujours le même chemin trop long.
- **P3 sature toute la radio.** Avec 30 % d'abonnés en plus et une croissance plus forte, les 16 stations sont limitées par la radio, et 16 % de la demande est perdue, presque uniquement du best effort. La fibre, elle, reste à 64 % : M3 l'a dimensionnée pour cette demande.
- **D1 (panne de S09).** M1 rattache les abonnés de S09 aux stations voisines, déjà chargées : elles écrêtent plus de best effort (3 389 au lieu de 2 793).
- **D2 (coupure de L12) montre l'apport de M4.** Le trafic de A6 passe par le secours L23 (S05–A6) construit par M4. C'est le seul cas où un lien sature : $\pi$ = 0,3 DT/Mbps sur L23 de 08h à 24h, car M4 l'a dimensionné pour la part protégée (70 %), pas pour tout le trafic. Le critique est servi comme en S0 (seule S01 reste bloquée) ; le surplus d'écrêtement est du best effort, à S16 et S04. **Sans les secours de M4**, la même coupure isole les 5 stations de A6 : seulement **64,4 %** de la demande est servie, et 60,6 % du critique.

## Validation

`tests/test_m5.py` vérifie automatiquement, sur le jeu `mini` après M1, M2 et M3, que :
- le modèle se résout ;
- chaque flux respecte la capacité de la fibre, chaque station sa capacité radio, et $0 \le v \le d$ ;
- tout le trafic servi sort par le cœur, dans la limite de $G_n$ ;
- la latence moyenne du critique de chaque station respecte $L_{max}$ ;
- `out_m5` contient une ligne par lien et créneau et une par station, classe et créneau ; $\pi$, $\nu$, $\mu$ sont $\ge 0$, et $\pi > 0$ seulement sur un lien saturé (écarts complémentaires) ;
- en réduisant la capacité radio, $\nu$ devient positive et le best effort est écrêté en premier ;
- une fibre coupée disparaît du réseau et le revenu ne peut que baisser ;
- les secours de M4 sont ajoutés au réseau avec leur capacité ;
- un scénario de panne lit le réseau du scénario de base ;
- lancer M5 sans M3 donne une erreur claire.

## Limites

- **Latence moyenne, pas par chemin.** La contrainte porte sur la moyenne pondérée des chemins d'une station : un petit débit peut passer par un chemin plus long que $L_{max}$ si le reste compense. Une garantie par chemin demanderait des variables binaires (choix d'un chemin unique), et ferait de M5 un PLNE sans duales.
- **Latence fixe par lien.** On ignore la file d'attente : en réalité, la latence augmente quand un lien approche de la saturation.
- **Créneaux indépendants.** Aucun trafic n'est reporté d'un créneau à l'autre.
- **Rétroaction sans effet sur S0.** $\pi = 0$ partout : la fibre de M3 n'est jamais le goulot. Réduire la marge θ de M3 ne suffit pas : avec $\theta = 0$, les liens se remplissent, mais la radio limite le trafic avant la fibre et les duales restent dégénérées. La rétroaction M5 → M3 n'agit qu'après une coupure de fibre (expérience R1, chapitre 6), ou si la radio était élargie.
