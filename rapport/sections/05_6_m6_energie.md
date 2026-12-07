# 5.6 M6 : énergie des sites avec batteries (PL)

*Rédaction : Membre 6. Code : `modules/m6_energie/model.py`, onglet `app/onglets/m6.py`, tests `tests/test_m6.py`.*

## Problème

Chaque station ouverte par M1 consomme de l'électricité. Sa consommation compte trois parties :
- une part fixe ;
- une part par canal radio attribué par M2 ;
- une part proportionnelle au trafic.

Le trafic suit le profil horaire de la journée, de 25 % de la pointe la nuit à 100 % le soir. L'électricité du réseau coûte :
- 0,20 DT/kWh la nuit ;
- 0,28 DT/kWh le jour ;
- 0,40 DT/kWh le soir.

Chaque site a une batterie de 22 à 40 kWh. M6 décide, créneau par créneau, combien acheter au réseau et quand charger ou décharger la batterie, pour alimenter les stations au moindre coût.

En temps normal, la batterie garde une réserve d'environ 30 %. Pendant une coupure d'électricité (scénario D3), cette réserve devient utilisable. Si la batterie ne suffit pas, le site s'éteint ; l'énergie manquante est pénalisée.

M6 est un **module complémentaire** : un échec donne un avertissement, mais la chaîne continue. C'est le seul module de la chaîne qui est un **PL pur**. Ses valeurs duales ont donc un sens économique direct.

## Modèle

**Ensembles.**
- $I'$ : sites ouverts par M1 (table `demande` du scénario).
- $H$ : 6 créneaux de $\tau_h$ = 4 h (table `creneaux`).

**Paramètres**

| Paramètre | Signification |
|---|---|
| $Cons_{ih} = \tau_h \,(P0_i + p_c\, n_i + p_t\, \text{dem}_i\, \varphi_h)$ | consommation (kWh) : $n_i$ canaux de M2, demande de M1, facteur horaire $\varphi_h$ |
| $prix_h$ | tarif du créneau (DT/kWh) |
| $dispo_{ih} \in \{0,1\}$ | réseau électrique disponible (0 pendant une coupure) |
| $Gmax$ | puissance souscrite par site (10 kW) |
| $Smax_i$, $R_i$, $S0_i$ | capacité, réserve (30 %) et charge initiale (60 %) de la batterie |
| $Pc_i$, $Pd_i$ | puissances maximales de charge et de décharge (5 kW) |
| $\eta_c$, $\eta_d$ | rendements de charge et de décharge (0,95) |
| $M$ | pénalité par kWh non fourni (50 DT) |

**Variables** (toutes continues et ≥ 0) :
- $g_{ih}$ : énergie achetée ;
- $c_{ih}$ et $d_{ih}$ : énergie chargée et déchargée ;
- $s_{ih}$ : stock en fin de créneau ;
- $w_{ih}$ : énergie non fournie.

$$
\min \; \sum_{i \in I'} \sum_{h \in H} \big( prix_h \, g_{ih} + M \, w_{ih} \big)
$$

| Contrainte | Portée | Rôle |
|---|---|---|
| $g_{ih} + d_{ih} - c_{ih} + w_{ih} = Cons_{ih}$ | $\forall i, h$ | bilan énergétique (duale $\lambda_{ih}$) |
| $s_{ih} = s_{i,h-1} + \eta_c c_{ih} - d_{ih} / \eta_d$, avec $s_{i0} = S0_i$ | $\forall i, h$ | dynamique du stock |
| $s_{ih} \le Smax_i$ | $\forall i, h$ | capacité de la batterie (duale : valeur d'un kWh de batterie) |
| $s_{ih} \ge R_i\, dispo_{ih}$ | $\forall i, h$ | réserve hors coupure, libérée pendant une coupure |
| $c_{ih} \le \tau_h Pc_i$, $d_{ih} \le \tau_h Pd_i$ | $\forall i, h$ | puissances de la batterie |
| $g_{ih} \le \tau_h\, Gmax\, dispo_{ih}$ | $\forall i, h$ | pas d'achat pendant une coupure |
| $s_{i,\lvert H \rvert} \ge S0_i$ | $\forall i$ hors coupure | journée cyclique |

**Classe.** C'est un PL : toutes les variables sont continues. Il est toujours réalisable, puisque $w$ peut absorber n'importe quel manque.

**Choix de modélisation.**
- **Pas de journée cyclique pour un site coupé.** Un jour de coupure, sa batterie peut finir plus bas qu'elle n'a commencé ; elle se rechargera le lendemain. Sans cette exception, une coupure en soirée ne laisserait utiliser que $Smax - S0$, soit 40 % de la batterie. Le site s'éteindrait alors que sa batterie contient encore de l'énergie.
- **Délégation d'un site.** C'est celle de la majorité des abonnés qu'il sert (affectation de M1). Une coupure sur une délégation touche donc les sites qui la desservent.
- **Créneaux coupés par défaut.** Si on ne les précise pas, la coupure couvre les créneaux consécutifs de plus forte consommation : c'est le cas le plus défavorable. Pour 8 h, ce sont 16h-24h.
- **Données des scénarios de panne.** Les canaux viennent de M2 sur le scénario courant. Pour un scénario de panne, où M2 n'est pas relancé, ils viennent du réseau de référence.

## Taille et résolution

Sur la référence S0 (16 sites ouverts, 6 créneaux), M6 compte **480 variables et 688 contraintes**. Il est résolu en **moins de 0,01 s**.

## Résultats

**Journée normale** (S0)

| Indicateur | Valeur |
|---|---|
| Consommation des 16 sites | 1 659,7 kWh par jour (77 à 134 kWh selon le site) |
| Coût énergétique | **457,1 DT par jour** |
| Coût si tout était acheté au moment de la consommation | 490,8 DT par jour |
| Économie grâce aux batteries | 33,7 DT par jour, soit 6,9 % |
| Énergie restituée par les batteries | 188,8 kWh |
| Part des achats en heures creuses (0,20 DT) | 44 % |
| Énergie non fournie | 0 |

Les batteries font de l'**arbitrage tarifaire** :
- elles se chargent la nuit à 0,20 DT/kWh (209 kWh entre 00h et 08h) ;
- elles se déchargent le soir, à 0,40 DT/kWh (189 kWh entre 16h et 24h).

L'arbitrage est limité par la journée cyclique : chaque batterie doit retrouver sa charge initiale le soir, et ne peut donc échanger que la marge entre $S0$ et $Smax$.

**Valeurs duales.**
- **Coût marginal λ.** En journée normale, λ vaut exactement le tarif du créneau : 0,20, 0,28 ou 0,40 DT/kWh. Un kWh de plus se paie simplement au réseau.
- **Valeur d'un kWh de batterie** (duale de $s \le Smax$). Elle est au plus de **0,11 DT** par jour. Un kWh de capacité en plus ne servirait qu'à décaler un kWh de 0,28 vers 0,40 DT, moins les pertes. Sur 10 ans, cela fait environ 400 DT, de l'ordre du prix d'un kWh de batterie, sans compter son vieillissement. **Agrandir les batteries n'est donc pas rentable pour l'arbitrage seul.**

![Énergie du site S09](../figures/m6_energie_S0.png)

*Figure 5.6. Site S09 (La Marsa), le site qui sert le plus d'abonnés. À gauche, journée normale : charge la nuit, décharge le soir. À droite, coupure de 8 h de 16h à 24h (zone rosée) : la batterie, réserve comprise, est vidée ; il manque 7 kWh et λ monte à 50 DT/kWh.*

**Coupure de 8 h** (scénario D3, délégation de La Marsa, site S09)
- Pendant la coupure, S09 consomme 33 kWh ; sa batterie pleine (27,3 kWh) n'en restitue que 26.
- Il manque **7,0 kWh** : la station est éteinte environ 1 h 40 sur 8 h.
- Le coût marginal λ passe de 0,40 à **50 DT/kWh**, la pénalité de non-fourniture, sur les deux créneaux coupés.
- La valeur d'un kWh de batterie saute à **47,2 DT** juste avant la coupure : $M\,\eta_d$, moins le prix de la recharge. Un kWh de batterie en plus éviterait 0,95 kWh de coupure.

Ces duales montrent **où une batterie plus grande serait rentable** : sur les sites exposés aux coupures, et pas ailleurs.

**Sensibilité** (S0)

| Variante | Coût (DT/jour) | Non fourni (kWh) | Sites à autonomie insuffisante | λ max (DT/kWh) |
|---|---|---|---|---|
| Référence | 457,1 | 0 | 0 | 0,40 |
| Coupure de 8 h (S09) | 448,1 | 7,0 | 1 | 50 |
| Coupure de 12 h (S09, 12h-24h) | 443,6 | 23,2 | 1 | 50 |
| Coupure de 8 h, M = 200 DT | 448,1 | 7,0 | 1 | 200 |
| Puissance souscrite 5 kW au lieu de 10 | 466,3 | 16,0 | 4 | 50 |
| Rendement de batterie 0,80 | 476,9 | 0 | 0 | 0,40 |

- **Le coût d'achat baisse pendant une coupure,** puisque le site n'achète plus rien. La vraie perte est l'énergie non fournie, qui pèse dans l'objectif à 50 DT/kWh.
- **La pénalité M ne change pas la solution.** Avec M = 200 DT, la batterie est déjà vidée au maximum. Seules les duales changent, puisqu'elles valent M.
- **Avec 5 kW souscrits, 4 sites ne peuvent pas être alimentés au pic du soir, même sans coupure.** Leur consommation dépasse 20 kWh par créneau, et la batterie ne compense qu'une partie. Le choix de la puissance souscrite est donc contraint par les sites les plus chargés.
- **Un mauvais rendement (0,80) réduit l'arbitrage** de 189 à 159 kWh et coûte 20 DT par jour de plus.

**Autonomie.** Sur batterie pleine, au pic de consommation, les sites tiennent de **4,3 h (S25) à 9,9 h (S03)**. 12 sites sur 16 ont moins de 8 h d'autonomie : ils perdraient de l'énergie lors d'une coupure de 8 h au pic. L'onglet M6 les montre sur une carte colorée selon l'autonomie.

## Validation

`tests/test_m6.py` vérifie automatiquement sur le jeu `mini`, après M1 et M2, que :
- le modèle se résout ;
- le bilan est respecté sur chaque site et chaque créneau ;
- le stock reste entre la réserve et la capacité ;
- la journée est cyclique ;
- rien n'est perdu sans coupure ;
- l'objectif est égal au coût des achats plus la pénalité ;
- λ vaut le tarif quand l'achat n'est pas à sa borne ;
- pendant une coupure, il n'y a aucun achat, la batterie se décharge, de l'énergie est perdue, λ vaut M et la valeur de la batterie dépasse 1 DT/kWh ;
- sans M2, une erreur claire apparaît (« lancer M2 d'abord ») ;
- la coupure par défaut du scénario D3 touche au moins un site ouvert.

## Limites

- **Journée type.** Le modèle porte sur une seule journée de 6 créneaux de 4 h. Une coupure de 2 h ne se modélise pas finement, et le vieillissement de la batterie est ignoré.
- **Pas de rétroaction vers le trafic.** Une station éteinte (w > 0) ne réduit pas le trafic dans M5. Le lien se fait par M7, qui donne la priorité aux sites dont la batterie est sous tension.
- **Délégation d'un site.** Dans les données générées, chaque site dessert sa propre délégation. Une coupure sur une délégation ne touche donc qu'un site. Des sites géolocalisés par délégation donneraient des coupures plus étendues.
