# Plan de reformulation de M4 et M5 (licence Gurobi limitée)

**Statut : en attente.** Ce plan ne s'applique que si l'équipe ne peut pas obtenir de licence académique Gurobi. Tant que ce n'est pas confirmé, M4 et M5 suivent la documentation d'origine.

**Date limite de décision :** avant que les Membres 4 et 5 commencent à coder leur modèle (étape 2 de la roadmap). Changer de formulation après coup coûterait une réécriture.

## 1. Pourquoi

Sans licence académique, `gurobipy` refuse tout modèle de plus de **2 000 variables ou 2 000 contraintes**. Avec le jeu `normale` (25 sites, 8 nœuds, environ 35 liens, donc 70 arcs, 6 créneaux) :

| Module | Variables | Contraintes | Passe ? |
|---|---|---|---|
| M5 actuel (un flux par station et par classe) | ≈ 21 300 | ≈ 12 000 | non |
| M4 actuel (30 coupures) | ≈ 2 900 | ≈ 2 070 | non |
| M1, M2, M3, M6, M7 | < 1 300 | < 1 000 | oui |

## 2. M5 : un flux agrégé par classe

### Idée

Tout le trafic a la même destination (la passerelle ω). Un multiflot dont toutes les commodités vont vers le même puits peut donc être remplacé par **un seul flot par classe et par créneau**. Les chemins de chaque station se retrouvent après résolution par décomposition du flot. La reformulation est exacte, sauf pour la contrainte de latence : elle ne peut plus être écrite station par station, et devient une latence moyenne du trafic critique sur tout le réseau, par créneau.

### Modèle

**Variables.** f(a,q,h) ≥ 0 : débit de la classe q sur l'arc a au créneau h. v(i,q,h) ≥ 0 : trafic écrêté (inchangé).

```latex
\max \; \sum_{h,i,q} \rho_q \,(d_{iqh} - v_{iqh}) \; - \; M \sum_{h,i} v_{i,crit,h} \; - \; \kappa \sum_{h,q} \sum_{a \in A} lat_a \, f_{aqh}
```

```latex
\begin{aligned}
& \sum_{a \in \delta^+(n)} f_{aqh} - \sum_{a \in \delta^-(n)} f_{aqh} =
  \begin{cases} d_{nqh} - v_{nqh} & n \in I' \\ -\sum_{i \in I'} (d_{iqh} - v_{iqh}) & n = \omega \\ 0 & \text{sinon} \end{cases}
  && \forall n, q, h \quad \text{(conservation)} \\
& \sum_{q} \big( f_{uv,qh} + f_{vu,qh} \big) \le cap_l && \forall l = \{u,v\}, h \quad (\pi_{lh}) \\
& \sum_{q} (d_{iqh} - v_{iqh}) \le Rad_i && \forall i \in I', h \quad (\nu_{ih}) \\
& \sum_{a \in A} lat_a \, f_{a,crit,h} \le Lmax \sum_{i \in I'} (d_{i,crit,h} - v_{i,crit,h}) && \forall h \quad (\mu_h) \\
& 0 \le v_{iqh} \le d_{iqh}, \quad f_{aqh} \ge 0
\end{aligned}
```

### Taille

| | Formule | Valeur avec `normale` |
|---|---|---|
| Variables | 2·\|A\|·\|H\| + \|I'\|·\|Q\|·\|H\| | 840 + 300 = **1 140** |
| Contraintes | (\|N\|+1)·\|Q\|·\|H\| + \|L\|·\|H\| + \|I'\|·\|H\| + \|H\| | 408 + 210 + 150 + 6 = **774** |

Marge : le modèle reste sous 2 000 variables jusqu'à environ **70 liens** fibre.

### Ce qui change

- Les duales π (fibre) et ν (radio) gardent le même sens. μ n'est plus par station mais **par créneau** : c'est le coût de l'exigence de latence sur tout le réseau.
- Pour les cartes et le KPI de latence par station, on décompose le flot de la classe `crit` en chemins station → ω, avec une fonction ajoutée dans `modules/m5_routage/`. Ça n'est que de l'affichage, aucune variable de plus.
- **Limite à écrire dans le rapport :** la QoS est garantie en moyenne pour tout le réseau, pas pour chaque station. Une station peut donc dépasser Lmax si les autres compensent.

## 3. M4 : un sous-ensemble de coupures

### Idée

Le flux de secours est déjà agrégé (un seul flot par coupure). C'est le nombre de coupures |Φ| qui fait grossir le modèle : une copie du réseau par coupure. On ne garde dans le modèle que les **K coupures les plus graves**, puis on vérifie les autres une par une après résolution.

### Choix des coupures (paramètre `m4_nb_coupures`, défaut K = 10)

1. On exclut les **ponts d'accès** : le lien qui relie à lui seul une station au réseau (calculé avec `networkx.bridges`). Ces stations sont déclarées « non protégeables » sans résolution, car aucun secours n'est possible.
2. Parmi les autres liens actifs de M3, on garde les **K plus chargés** (`flux_gbps` de `out_m3`, phase 2). Ce sont les coupures qui déplacent le plus de trafic.

### Modèle

Il est identique à celui de la documentation, avec Φ = les K liens retenus au lieu de L₀ et m(i,φ) défini seulement pour les sites qui ne sont pas reliés par un pont.

### Vérification des coupures écartées

Une fois les secours choisis (b, e fixés), on résout pour chaque coupure non retenue un **petit PL séparé** : le flot de secours sur le réseau final, avec m(i) comme variable d'écart. Chaque PL compte environ 100 variables, sous la limite. Résultat : chaque coupure est marquée protégée ou non, et l'analyse reste complète sur tous les liens.

### Taille

| | Formule | Valeur (K = 10) |
|---|---|---|
| Variables | K·\|A\| + K·\|I'\| + \|L₁\| + \|L\| | 700 + 250 + 50 ≈ **1 000** |
| Contraintes | K·(\|N\|+1) + K·\|L\| + \|L₀\| + \|L₁\| | 340 + 350 + 40 ≈ **730** |

Marge : K peut monter à environ **20** coupures avant d'atteindre la limite.

**Limite à écrire dans le rapport :** les secours sont dimensionnés pour les K coupures les plus graves seulement. Les autres coupures sont vérifiées après coup, mais n'influencent pas le choix des secours.

## 4. Modifications dans le dépôt (au moment de l'exécution)

| Fichier | Modification |
|---|---|
| Documentation du projet, sections M4 et M5 | Remplacer les modèles par ceux de ce plan, ajouter les deux limites |
| `core/db.py`, table `out_m5` | Ajouter `'creneau'` aux valeurs de `type`, pour porter μ_h |
| `core/db.py`, table `out_m4` | Ajouter une colonne `analyse` : `modele`, `verif_posteriori` ou `pont` |
| `core/base_module.py` | Avant `optimize()`, comparer `NumVars` et `NumConstrs` à 2 000 et renvoyer un message clair (au lieu de l'erreur Gurobi), pour **tous** les modules |
| `generator/generate_data.py` | Plafonner le nombre de liens candidats (environ 60) |
| `parametres.xlsx` | Ajouter `m4_nb_coupures` (10) |
| `modules/m4_securisation/model.py`, `modules/m5_routage/model.py` | Docstrings mis à jour |
| `tests/test_m4.py`, `tests/test_m5.py` | Vérifier, sur le jeu `normale`, que le modèle reste sous 2 000 variables et 2 000 contraintes |

Le contrôle de taille dans `core/base_module.py` est utile même avec une licence académique : il signale tôt un jeu de données trop gros.

## 5. Vérification

1. Exécuter M4 et M5 sur `normale` avec la licence limitée actuelle : aucune erreur « Model too large ».
2. Comparer M5 agrégé et M5 d'origine sur le jeu `mini` (qui tient dans la limite) : même revenu quand la contrainte de latence n'est pas active ; revenu agrégé supérieur ou égal sinon, puisque la QoS moyenne est moins stricte.
3. M4 : vérifier qu'une coupure retenue dans le modèle et la même coupure vérifiée après coup donnent le même trafic non protégé.

## 6. À communiquer à l'équipe

- **Membre 5 :** M5 a moins de variables, μ est indexé par créneau, et il faut ajouter la décomposition du flot pour l'affichage.
- **Membre 4 :** choix des K coupures, détection des ponts, vérification des coupures écartées.
- **Membre 2 :** les deux changements de schéma de la section 4.
- **Membre 1 :** le plafond sur le nombre de liens candidats.
