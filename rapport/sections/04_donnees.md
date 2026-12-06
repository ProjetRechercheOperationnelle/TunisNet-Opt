# 4. Données : générateur synthétique

*Rédaction : Membre 1. Code : `generator/generate_data.py`, `generator/delegations.py`.*

Aucun opérateur ne publie la position de ses antennes ni la charge de son réseau. Les 12 fichiers d'entrée sont donc produits par un générateur synthétique. Il s'appuie sur la géographie et la population réelles du Grand Tunis et sur des ordres de grandeur techniques publics. Le générateur est déterministe : avec la même graine (42, dans `config/settings.yaml`), il produit les mêmes fichiers, ce qui rend tous les résultats du rapport reproductibles.

```
python generator/generate_data.py --taille normale                       # -> data/raw/
python generator/generate_data.py --taille mini --sortie tests/fixtures/mini
python -m core.loader                                                    # -> data/tunisnet.db
```

## 4.1 Sources

- **Population** : recensement général de la population et de l'habitat (RGPH) du 6 novembre 2024, Institut National de la Statistique. Chiffres par délégation pour les 48 délégations des gouvernorats de Tunis (1 075 306 hab.), Ariana (668 552), Ben Arous (722 828) et Manouba (418 354), soit **2 885 040 habitants**.
- **Coordonnées** : centre approximatif de chaque délégation, à quelques centaines de mètres près. Cette précision suffit pour des distances de l'ordre du kilomètre.
- **Lieux sensibles** : 8 lieux réels, dont l'aéroport Tunis-Carthage, les hôpitaux Charles Nicolle, La Rabta et régional de Ben Arous, la Kasbah, l'Assemblée au Bardo, le port de Radès et le Centre urbain nord.

## 4.2 Méthode de génération

1. **Zones de demande.** On crée une zone par délégation, légèrement décalée autour de son centre. Dans le jeu `normale`, les délégations les plus peuplées sont découpées jusqu'à obtenir 50 zones. Le jeu `mini` garde les 15 délégations les plus proches du centre de Tunis.
   - Nombre d'abonnés = population × 5 % × un bruit lognormal d'écart-type 0,15.
   - Débit de pointe par abonné : tiré entre 0,08 et 0,12 Mbps.
   - Zones sensibles : la zone la plus proche de chaque lieu sensible (6 en `normale`, 3 en `mini`).
2. **Sites candidats.**
   - **Positions** : k-moyennes pondérées par la demande. Les sites sont donc plus denses là où la demande est forte.
   - **Portée** : max(1,8 × rayon du groupe de zones, 1,1 × distance au site voisin), bornée entre 2 et 6 km. Chaque zone a ainsi plusieurs sites candidats, ce qui laisse un vrai choix à M1.
   - **Zones sensibles** : la portée des deux sites les plus proches est étendue si nécessaire, pour que la double couverture exigée par M1 soit toujours possible.
3. **Capacité radio**, cohérente avec M2.
   - Un canal offre 20 MHz × 15 bit/s/Hz = 300 Mbps, et un site a au plus 4 canaux, soit 1 200 Mbps.
   - Un site qui a *deg* voisins à moins de d_H = 3 km reçoit au plus ⌊(n − deg)/(deg + 1)⌋ canaux, où n est le nombre de canaux du spectre. Cette borne garantit que l'allocation de M2 (même canal et canaux adjacents interdits entre voisins proches) reste réalisable.
   - La capacité en abonnés est égale à la capacité radio divisée par le débit moyen, à ±10 % près.
4. **Sites existants et coûts.**
   - Les 20 % de sites dont le groupe porte le plus de demande sont « existants » : ils sont imposés dans M1 et coûtent 60 000 à 120 000 DT de mise à niveau.
   - Un site neuf coûte 250 000 à 450 000 DT (pylône, alimentation, équipements).
5. **Budget.** Le budget est égal au coût des sites existants plus 55 % du coût des sites neufs. Il vaut au moins 1,15 fois le coût d'une double couverture des zones sensibles, pour que le scénario de référence soit toujours réalisable.
6. **Backbone.**
   - Nœuds : 2 nœuds cœur (Belvédère, Charguia) et des nœuds d'agrégation placés par k-moyennes sur les sites.
   - Liens entre nœuds : un anneau entre les nœuds d'agrégation, un raccordement de chacun au cœur le plus proche, et un lien entre les deux cœurs.
   - Accès : 2 liens candidats par site, vers ses deux nœuds les plus proches.
   - Longueur d'un lien = distance à vol d'oiseau × 1,3, pour tenir compte du tracé réel.
   - Coûts : 15 000 DT fixes + 25 000 DT/km, plus 4 000 DT par Gbps de capacité.
7. **Autres tables.**
   - 6 créneaux de 4 h, avec une pointe le soir.
   - 2 périodes de planification, avec une croissance ×1,35 à l'an 3 et une actualisation de 8 % par an.
   - 2 classes de trafic : critique (20 %) et best effort.
   - Énergie par site, avec une batterie de 20 à 40 kWh et un tarif heures pleines / heures creuses.
   - Maintenance : durées d'intervention, priorités et environ 1 site sur 12 en alarme.

## 4.3 Hypothèses et justification

| Hypothèse | Valeur | Justification |
|---|---|---|
| Part d'abonnés | 5 % de la population | Part de marché d'un nouvel opérateur × adoption de la 5G |
| Débit de pointe | 0,08 à 0,12 Mbps par abonné | Débit moyen simultané à l'heure de pointe, pas le débit crête |
| Canal | 20 MHz, 15 bit/s/Hz, soit 300 Mbps | Site à 3 secteurs avec MIMO |
| Canaux par site | au plus 4 | Bande disponible pour un opérateur |
| Taux de charge maximal ρ | 0,85 | Marge contre les pointes et la dégradation radio |
| Distances d'interférence | d_H = 3 km, d_S = 5,5 km | Ordre de grandeur de la portée urbaine des macro-cellules |
| Sites existants | 20 % des sites | Zones denses déjà équipées par l'opérateur |

## 4.4 Ordres de grandeur obtenus

| Indicateur | `mini` | `normale` |
|---|---|---|
| Zones de demande (dont sensibles) | 15 (3) | 50 (6) |
| Sites candidats (dont existants) | 8 | 25 (5) |
| Abonnés | 29 297 | 143 690 |
| Demande de pointe | 2 899 Mbps | 14 284 Mbps |
| Capacité radio utile (ρ × capacité totale) | 6 120 Mbps | 23 970 Mbps |
| Zones atteignables par au moins un site | 100 % | 98 % |
| Zones sensibles atteignables par 2 sites | 3 / 3 | 6 / 6 |
| Couples zone-site à portée | 31 | 115 |
| Paires de sites à moins de d_H | 4 | 3 |
| Liens candidats (backbone et accès) | 22 | 63 |
| Budget de M1 | — | 4 440 000 DT (sur 7 670 000 DT pour tous les sites) |

La capacité utile dépasse la demande d'environ 70 %. Le budget, lui, ne permet d'ouvrir qu'une partie des sites. **Le facteur limitant de M1 est donc le budget, pas la capacité**, ce qui rend les arbitrages de M1 intéressants (section 5.1).

## 4.5 Contrôles et limites

- Après chaque génération, la fonction `bilan()` affiche les contrôles du tableau ci-dessus. Ensuite, `core/loader.py` vérifie au chargement que chaque fichier a les colonnes attendues et ne contient pas de valeur négative.
- Le jeu `mini` sert aux tests automatiques : M1 y est résolu en quelques millisecondes.
- **Limites.**
  - Les coordonnées sont des centres approximatifs de délégations.
  - La demande est supposée uniforme à l'intérieur d'une zone.
  - Les coûts et les paramètres radio sont des ordres de grandeur, pas des tarifs d'opérateur.
  - Ces données servent à comparer des décisions entre scénarios, pas à dimensionner un réseau réel.
