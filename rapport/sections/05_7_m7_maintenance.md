# 5.7 M7 : tournée de maintenance (PLNE)

*Rédaction : Membre 7. Code : `modules/m7_maintenance/model.py`, onglet `app/onglets/m7.py`, tests `tests/test_m7.py`.*

## Problème

Un technicien part du dépôt (Tunis centre) à 8h. Il dispose d'une journée de 8 h pour visiter des sites et y intervenir (de 30 min à 2 h selon le site), puis revenir au dépôt. Il ne peut pas tout faire : M7 choisit **quels sites visiter et dans quel ordre**, pour traiter la plus grande priorité possible.

La priorité d'un site combine les résultats des autres modules :
- **ses abonnés**, selon M1 ;
- **sa vulnérabilité**, selon M4 : un site non protégeable contre une coupure de fibre gagne un bonus ;
- **le stress de sa batterie**, selon M6.

Les sites **en alarme** et les sites **en panne** du scénario sont **obligatoires**.

C'est un problème de voyageur de commerce avec sélection des sites (*prize-collecting TSP*). M7 est un module complémentaire.

## Modèle

**Ensembles.**
- $V = \{0\} \cup V'$ : le dépôt 0 et les sites candidats $V'$.
- $V'$ réunit les 12 sites les plus prioritaires parmi les sites ouverts par M1 et les sites en panne. Les obligatoires y entrent toujours.
- $O \subset V'$ : sites obligatoires.

**Paramètres**

| Paramètre | Signification |
|---|---|
| $t_{ij}$ | temps de trajet : distance de Haversine × 1,3 (détours) / 25 km/h |
| $s_i$ | durée d'intervention (table `maintenance_sites`) |
| $T_{max}$ | durée de la journée (8 h) |
| $n = \lvert V' \rvert$ | nombre de sites candidats |
| $\lambda$ | petit poids sur le temps de trajet (0,1 par heure), pour départager deux tournées de même priorité |
| $p_i$ | priorité, détaillée ci-dessous |

$$
p_i = p^0_i + a_1 \frac{\text{abonnés}_i}{1000} + a_2 \, \mathbb{1}[i \text{ non protégeable}] + a_3 \, \frac{\text{déchargé}_i + \text{non fourni}_i}{Smax_i}
$$

- $p^0_i$ : priorité de base (1 à 5) ;
- $a_1 = 1$ : les abonnés viennent de M1 ;
- $a_2 = 3$ : le caractère non protégeable vient de M4 ;
- $a_3 = 2$ : le dernier terme est le stress de la batterie, mesuré avec M6 en **batteries équivalentes** (nombre de cycles plus énergie manquante).

Si M4 ou M6 n'a pas encore tourné, son terme vaut 0 et un KPI le signale. Dans les scénarios de panne D1 à D3, M4 ne tourne pas : M7 reprend alors le résultat de M4 du scénario de base, puisque le réseau y est gelé.

**Variables**
- $x_{ij} \in \{0,1\}$ : le technicien va de $i$ à $j$ ;
- $y_i \in \{0,1\}$ : le site $i$ est visité ;
- $u_i \in \{1, \dots, n\}$, entière : rang de visite (formulation MTZ).

$$
\max \; \sum_{i \in V'} p_i \, y_i \; - \; \lambda \sum_{i \ne j} t_{ij} \, x_{ij}
$$

| Contrainte | Portée | Rôle |
|---|---|---|
| $\sum_{j \ne i} x_{ij} = y_i$ et $\sum_{j \ne i} x_{ji} = y_i$ | $\forall i \in V$ | entrer et sortir une fois de chaque site visité |
| $y_i \le y_0$ | $\forall i \in V'$ | une visite impose de partir du dépôt |
| $y_i = 1$ | $\forall i \in O$ | sites obligatoires |
| $u_i - u_j + n\, x_{ij} \le n - 1$ | $\forall i \ne j \in V'$ | élimination des sous-tours (MTZ) |
| $\sum t_{ij} x_{ij} + \sum s_i y_i \le T_{max}$ | | durée de la journée |

**Classe.** Toutes les variables sont entières : c'est un PLNE.

**Choix de modélisation.**
- **Tournée vide permise.** La spécification impose $y_0 = 1$. Nous l'avons remplacé par $y_i \le y_0$ : si aucun site ne tient dans $T_{max}$, le technicien ne sort pas. Avec $y_0 = 1$, le modèle aurait été infaisable dans ce cas, car il aurait fallu quitter le dépôt sans pouvoir y revenir.
- **Obligatoires qui ne tiennent pas dans la journée.** Le modèle est alors infaisable. M7 lève l'obligation du site obligatoire le moins prioritaire, le marque **reporté au lendemain** et relance la résolution. Il recommence jusqu'à obtenir une tournée. M7 ne bloque donc jamais la chaîne, et le message indique les sites reportés.
- **Sites en panne.** Dans un scénario de panne, ce sont les sites ouverts dans le réseau de référence mais fermés dans le scénario. Ils gardent leurs abonnés de référence : ce sont eux qui sont privés de service.

## Taille et résolution

Avec 12 sites candidats, M7 compte **181 variables entières, dont 169 binaires, et 172 contraintes**. Gurobi le résout en **0,06 s**, dès le nœud racine. La relaxation continue donne 92,8, contre 82,7 pour la solution entière, soit un écart de 12 %. C'est faible pour une formulation MTZ, car le problème est petit.

## Résultats

**Référence S0** (8h-16h, 12 sites candidats)

| Indicateur | Valeur |
|---|---|
| Sites visités | 7 sur 12 : S07, S22, S10, S18, S16 (en alarme), S17, S21 |
| Priorité traitée | 56,3 % de la priorité des candidats |
| Durée | 7 h 56 : 4 h 30 d'interventions et 3 h 26 de trajet |
| Distance | 86 km |
| Retour au dépôt | 15h56 |
| Obligatoires reportés | aucun |

![Tournée S0](../figures/m7_tournee_S0.png)

*Figure 5.7. Tournée du technicien en S0. Les numéros donnent l'ordre de visite ; le site rouge est obligatoire (en alarme). Les sites gris sont reportés ; p est leur priorité.*

Le site S09 a la plus forte priorité (14,7) mais n'est pas visité. Il est isolé au nord-est (La Marsa) et demande 1 h d'intervention : faire le détour coûterait plus de temps que deux sites proches de la boucle. De même, S01 et S05 (13,9) sont laissés de côté au profit de S22 et S07, plus rapides à traiter (30 min contre 1,5 à 2 h).

M7 maximise donc la **priorité traitée par heure**, pas la priorité site par site. C'est l'intérêt d'un modèle d'optimisation par rapport à une simple liste triée par priorité.

**Sensibilité** (S0)

| Variante | Sites visités | Priorité traitée | Durée | Trajet | Distance |
|---|---|---|---|---|---|
| Référence (8 h, 25 km/h) | 7 | 56,3 % | 7,9 h | 3,4 h | 86,0 km |
| Journée de 6 h | 4 | 35,4 % | 5,8 h | 1,8 h | 45,5 km |
| Journée de 10 h | 8 | 69,1 % | 9,8 h | 3,3 h | 83,0 km |
| Vitesse de 15 km/h (embouteillages) | 5 | 42,4 % | 7,7 h | 4,2 h | 63,7 km |
| Vitesse de 40 km/h | 8 | 66,3 % | 7,7 h | 2,2 h | 87,7 km |
| λ = 2 au lieu de 0,1 | 7 | 56,3 % | 7,9 h | 3,4 h | 86,0 km |

- **Trafic.** La vitesse en ville pèse autant que la durée de la journée. À 15 km/h, le trajet prend plus de la moitié de la journée, et le technicien ne visite plus que 5 sites.
- **Le poids λ du trajet ne change pas la tournée.** Il ne sert qu'à départager deux tournées de même priorité.
- **Journée allongée.** Avec 10 h, S09 entre dans la tournée.

**Liens avec les scénarios.**
- **Panne D1 du site S09.** S09 devient obligatoire, avec ses 10 945 abonnés de référence. La tournée change : S07, S09, S10, S16, S17, S21, soit 6 sites, 52,8 % de la priorité et un retour à 15h46. S22 et S18 sont sacrifiés pour aller réparer S09.
- **Coupure D3 sur La Marsa** (M6). La batterie de S09 se vide : son stress passe de 0,38 à 1,21 batterie équivalente, et sa priorité de 14,7 à 16,4. Ce n'est pas suffisant pour justifier le détour d'une journée de 8 h. Un poids $a_3$ plus fort, ou l'obligation de visiter les sites qui ont perdu de l'énergie, l'imposerait.
- **Stress batterie en journée normale.** Toutes les batteries font le même cycle d'arbitrage : 0,38 batterie équivalente, soit le même terme $a_3$ pour tous. Ce terme ne départage les sites que lorsqu'une coupure en vide certaines.
- **M4.** Il n'est pas encore intégré : le bonus $a_2$ vaut 0 pour tous les sites. Le test `test_m7_priorites_des_autres_modules` vérifie qu'il s'applique dès que `out_m4` signale un site non protégeable.

## Validation

`tests/test_m7.py` vérifie automatiquement sur le jeu `mini`, après M1, M2 et M6, que :
- le modèle se résout ;
- la tournée est valide : rangs consécutifs, chaque site une seule fois, aucun sous-tour, obligatoires visités ;
- la durée respecte $T_{max}$ ;
- les heures d'arrivée sont égales aux trajets plus les interventions précédentes ;
- la priorité suit la formule ; M6 est bien lu ; le bonus de M4 s'ajoute quand `out_m4` signale un site ;
- avec une journée trop courte, l'obligatoire est reporté avec un message, sans infaisabilité ;
- dans un scénario de panne, le site en panne devient obligatoire, garde ses abonnés de référence et est visité ;
- sans M1, une erreur claire apparaît.

## Limites

- **Un seul technicien et une seule journée.** Plusieurs techniciens donneraient un problème de tournées de véhicules (VRP). Les sites reportés ne sont pas planifiés pour le lendemain.
- **Pas de fenêtres horaires.** Un site qu'on ne peut visiter que l'après-midi, par exemple, n'est pas modélisé.
- **Temps de trajet fixes.** Ils ne dépendent pas de l'heure ; un trajet en heure de pointe n'est pas plus long.
- **MTZ.** La formulation MTZ suffit pour 12 sites. Pour 50 sites ou plus, des coupes d'élimination de sous-tours ajoutées à la volée (*lazy constraints*) seraient plus efficaces.
