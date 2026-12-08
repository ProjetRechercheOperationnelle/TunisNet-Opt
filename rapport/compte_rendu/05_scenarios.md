# 5. Scénarios testés, résultats et analyse

## 5.1 Scénarios

Un scénario modifie les données d'entrée le temps du calcul, puis les restaure. Une panne gèle le réseau de la référence S0 ; par défaut, elle touche l'élément le plus critique.

| Scénario | Type | Modification |
|---|---|---|
| S0 | référence | aucune |
| P1 | planification | budget de M1 × 0,7 |
| P2 | planification | coûts des sites et de la fibre × 1,3 |
| P3 | planification | abonnés × 1,3 et croissance de la phase 2 × 1,2 |
| D1 | panne | panne du site S09, qui sert le plus d'abonnés |
| D2 | panne | coupure de la fibre L12 (A6–C1), la plus chargée |
| D3 | panne | coupure d'électricité de 8 h à La Marsa (site S09) |

Les 40 résolutions sont optimales, chacune en moins d'une demi-seconde.

## 5.2 Planification

| Indicateur | S0 | P1 | P2 | P3 |
|---|---|---|---|---|
| M1 Couverture des abonnés | 88,3 % | 75,6 % | 79,4 % | 76,0 % |
| M1 Stations ouvertes | 16 | 13 | 13 | 16 |
| M3 Fibre (km) / coût actualisé (M DT) | 130 / 3,75 | 98 / 2,84 | 113 / 4,24 | 127 / 3,74 |
| M4 Coupures entièrement protégées | 9 / 19 | 6 / 15 | 10 / 16 | 11 / 19 |
| M5 Demande servie | 94,5 % | 95,7 % | 93,9 % | 84,3 % |
| M5 Stations limitées par la radio | 13 / 16 | 10 / 13 | 12 / 13 | **16 / 16** |
| M6 Énergie (DT/jour) | 457 | 393 | 383 | 472 |
| M7 Priorité de maintenance traitée | 50,8 % | 58,9 % | 57,7 % | 51,6 % |

- **P1 (budget −30 %)** : 3 stations de moins, la couverture perd 12,7 points, et tout le réseau en aval se réduit (−32 km de fibre, −0,91 M DT). **Le budget de M1 est le levier le plus fort de la chaîne.**
- **P2 (coûts ×1,3)** : un réseau plus petit, mais plus cher (+13 % pour le backbone, +24 % pour la sécurisation).
- **P3 (demande ×1,3)** : la demande servie tombe à 84 %, et toutes les stations sont limitées par la radio alors que la fibre reste peu chargée. **Le goulot d'étranglement est le spectre (M2), pas la fibre (M3).**

## 5.3 Pannes

| Indicateur | S0 | D1 : antenne S09 | D2 : fibre L12 | D3 : électricité |
|---|---|---|---|---|
| M1 Couverture | 88,3 % | 82,3 % | 88,3 % | 88,3 % |
| M5 Demande servie | 94,5 % | 93,2 % | 90,2 % | 94,2 % |
| M5 Liens de fibre saturés | 0 | 0 | 1 (L23) | 0 |
| M6 Énergie non fournie | 0 | 0 | 0 | 7 kWh |
| M7 Sites obligatoires | 1 | 2 | 1 | 1 |

- **D1** traverse toute la chaîne : 4 887 abonnés perdent le service (M1), la station voisine S07 sature (M5), et S09 devient un site obligatoire de la tournée (M7).
- **D2** : le trafic critique est entièrement maintenu par le lien de secours L23 construit par M4. Mais L23 sature, et M5 écrête 3,1 Gbps de trafic best effort.
- **D3** : la batterie de S09 ne couvre que 4,3 h sur 8. Il manque 7 kWh, et le coût marginal de l'énergie λ monte de 0,4 à 50 DT/kWh.

## 5.4 Valeurs duales et rétroaction M5 → M3

Les duales des PL (M5, M6) indiquent la ressource à renforcer. Nous ne retenons que les duales **non dégénérées**, dont la plage de validité dépasse la capacité actuelle.

| Ressource | Duale | Recommandation |
|---|---|---|
| Radio | ν > 0 sur 10 à 16 stations selon le scénario | ajouter des canaux dans M2 (ressource rare du réseau) |
| Fibre | π > 0 seulement en D2 (L23, 0,30 DT/Mbps) | renforcer le secours L23 |
| Latence | μ > 0 sur S01 | raccourcir son chemin vers le cœur |
| Batterie | 47 DT/kWh en D3, contre 0,11 en temps normal | agrandir la batterie des sites exposés aux coupures |

**Rétroaction.** La rétroaction corrige le coût de capacité de M3 : $k_l \leftarrow k_l - 1000 \cdot J \cdot \sum_h \pi_{lh}$. Elle relance ensuite M3, M4 et M5 jusqu'à ce qu'aucune duale π ne soit plus utile. Sans saturation (S0 à P3), elle ne fait rien. Avec la fibre L12 coupée, elle fait entrer L23 dans le backbone (10 Gbps) en **une itération** : +69 350 DT d'investissement, +917 DT par jour de revenu, et la demande servie remonte de 90,2 % à 94,5 %. **Limite** : une duale est marginale. Elle estimait le gain à 12 000 DT par jour, alors que le gain réel mesuré est de 917 DT par jour. Il faut donc juger sur le coût et le revenu recalculés.
