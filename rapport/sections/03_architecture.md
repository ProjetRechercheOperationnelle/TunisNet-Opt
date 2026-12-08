# 3. Architecture globale

*Rédaction : Membre 2 (intégrateur). Code : `core/db.py`, `core/base_module.py`, `core/pipeline.py`, `config/settings.yaml`.*

L'architecture repose sur une idée simple : **les modules ne s'appellent jamais entre eux.** Chacun lit ses entrées dans une base commune et y écrit ses sorties. Cela permet à 7 personnes de développer 7 modèles en parallèle, de les tester séparément, puis de les enchaîner sans modifier leur code.

## 3.1 Vue en couches

```
  générateur synthétique ──► data/raw/ (12 fichiers CSV, JSON, XLSX)
                                   │  core/loader.py : contrôle des colonnes et des valeurs
                                   ▼
  ┌──────────────────────── Base SQLite commune (data/tunisnet.db) ────────────────────────┐
  │  12 tables d'entrée   │   8 tables de sortie (out_m1 … out_m7, demande)   │  runs, scenarios │
  └────────────────────────────────────────────────────────────────────────────────────────┘
        ▲ lecture / écriture                                   ▲ lecture
        │                                                      │
  Modules M1 … M7 (une classe OptimModule chacun)        Application Streamlit (chapitre 7)
        ▲
        │ enchaînement, scénarios, duales
  core/pipeline.py · core/scenarios.py · core/duales.py
```

## 3.2 La base commune

| Famille | Tables | Rempli par |
|---|---|---|
| **Entrées** (12) | `sites_candidats`, `zones_demande`, `canaux`, `noeuds_backbone`, `liens_candidats`, `periodes`, `creneaux`, `classes_trafic`, `energie_sites`, `tarifs_energie`, `maintenance_sites`, `parametres` | `core/loader.py`, à partir de `data/raw/` |
| **Sorties** (8) | `out_m1` … `out_m7`, et `demande` (demande par site, écrite par M1 et lue par M2 à M6) | chaque module, à la fin de sa résolution |
| **Système** (2) | `runs` (journal : statut, objectif, écart, temps, message, indicateurs), `scenarios` (définition et modifications) | `OptimModule.executer`, `core/scenarios.py` |

Trois règles rendent la base sûre à partager :
- **Chaque ligne de sortie porte un `scenario_id`.** Écrire les sorties d'un scénario remplace uniquement les lignes de ce scénario. Plusieurs scénarios coexistent donc dans la même base, et l'application peut les comparer.
- **Aucune donnée n'est codée en dur dans un module.** Les paramètres métier (budget, marges, pénalités…) sont dans la table `parametres` et peuvent être remplacés au lancement. Les paramètres techniques (chemins, graine, limites du solveur) sont dans `config/settings.yaml`.
- **Le schéma ne change qu'avec l'accord de l'intégrateur.** Une colonne ajoutée par un module pourrait casser la lecture d'un autre.

Quand un module produit deux sortes de résultats, une colonne `type` les distingue. Par exemple, `out_m4` contient des lignes `lien` (secours construits) et des lignes `coupure` (trafic non protégé par coupure et par site).

## 3.3 Le contrat d'un module

Chaque module est une classe qui hérite de `OptimModule` et définit quatre méthodes :

```python
class M3Backbone(OptimModule):
    nom, type_pl, principal = "M3", "PLM", True
    def charger_entrees(self): ...   # lit la base : self.db.lire(...), self.db.parametres()
    def construire(self): ...        # crée self.model (gurobipy) : variables, contraintes, objectif
    def ecrire_sorties(self): ...    # écrit out_m3 pour self.scenario_id
    def kpis(self): ...              # [{"nom", "valeur", "unite"}] affichés par l'application
    def expliquer_iis(self, contraintes): ...   # facultatif : traduit un IIS en message clair
```

La méthode `executer()`, commune à tous, fait toujours la même chose : charger les entrées, construire le modèle, le résoudre avec les paramètres du solveur (limite de 60 s, écart d'optimalité de 1 %), interpréter le statut Gurobi, écrire les sorties et journaliser le run. Les statuts possibles sont :

| Statut | Condition Gurobi | Sorties écrites ? |
|---|---|---|
| `optimal` | `OPTIMAL` | oui |
| `limite_temps_solution` | `TIME_LIMIT` avec au moins une solution | oui, avec un avertissement |
| `limite_temps_sans_solution` | `TIME_LIMIT` sans solution | non |
| `infaisable` | `INFEASIBLE` ou `INF_OR_UNBD` : l'IIS est calculé et traduit | non |
| `erreur` | exception Python (donnée manquante, module précédent absent…) | non |

## 3.4 Enchaînement des modules

![Échanges entre modules](../figures/architecture_flux.png)

*Figure 3.1. Échanges de données entre les modules. Chaque flèche est une table de la base : le module cible lit ce que le module source a écrit. La flèche pointillée est la rétroaction M5 → M3 par les valeurs duales (chapitre 6).*

| Module | Lit (en plus des tables d'entrée) |
|---|---|
| M1 | — |
| M2 | `demande` (M1) |
| M3 | `demande` (M1) |
| M4 | `out_m1`, `demande` (M1), `out_m3` |
| M5 | `demande` (M1), `out_m2`, `out_m3`, `out_m4` |
| M6 | `out_m1`, `demande` (M1), `out_m2` |
| M7 | `out_m1`, `out_m4`, `out_m6` |

`core/pipeline.py` enchaîne les modules selon deux modes :
- **`complete`** (référence et planification) : M1 → M2 → M3 → M4 → M5 → M6 → M7. Tout le réseau est conçu, puis exploité.
- **`exploitation`** (pannes) : M1 en mode exploitation → M5 → M6 → M7. Le réseau d'un scénario de base est **gelé** : M1 garde ses stations et ne fait que réaffecter les zones, et M5, M6 et M7 lisent les sorties de M2, M3 et M4 du scénario de base.

L'ordre respecte les dépendances de la figure 3.1. M4 passe avant M5 pour que le routage puisse utiliser les liens de secours.

## 3.5 Règles d'infaisabilité

Une chaîne de modèles doit décider quoi faire quand l'un d'eux n'a pas de solution. Nos règles (`config/settings.yaml`, section `chaine`) :

| Module qui échoue | Effet | Raison |
|---|---|---|
| **Principal** : M1, M2, M3, M5 | **La chaîne s'arrête.** Les modules suivants ne sont pas lancés. | Sans antennes, fréquences, backbone ou routage, il n'y a pas de réseau à exploiter. Lancer la suite produirait des résultats faux. |
| **Complémentaire** : M4, M6, M7 | **Avertissement**, la chaîne continue. | Le réseau existe sans secours, sans plan énergétique ou sans tournée. Les modules suivants sont conçus pour s'en passer. |

Par exemple, M5 sans sortie de M4 route sur le seul réseau de M3, et M7 sans M4 met à 0 le terme « trafic non protégé » de la priorité. Plusieurs mécanismes font qu'un échec reste compréhensible :
- **IIS traduit.** Pour un modèle infaisable, Gurobi calcule un sous-ensemble irréductible de contraintes incompatibles (IIS), et chaque module le traduit en français (`expliquer_iis`). Pour M3, le message a la forme suivante : « M3 infaisable : les liens candidats ne peuvent pas acheminer la demande de *station* : *x* Gbps en phase 2, au plus *y* Gbps sur ses liens (*liste*), marge θ = 20 % comprise. Ajouter un lien candidat, augmenter capa_max_gbps ou réduire θ. »
- **Modèles toujours réalisables par construction**, quand c'est possible. M5 peut écrêter le trafic, avec une pénalité. M6 peut ne pas fournir de l'énergie, avec une pénalité. M7 peut faire une tournée vide. Ces modules signalent une situation dégradée par leurs indicateurs, au lieu d'échouer.
- **Prérequis vérifiés.** Un module qui ne trouve pas la sortie d'un module précédent s'arrête avec un message qui nomme le module à lancer d'abord.

## 3.6 Scénarios et rétroaction

Deux services complètent l'enchaînement :
- **`core/scenarios.py`** applique les modifications d'un scénario aux tables d'entrée, lance la chaîne dans le bon mode, puis restaure les tables, même en cas d'erreur (chapitre 8).
- **`core/pipeline.retroaction_m5_m3`** relance M3, M4 et M5 en corrigeant les coûts de capacité de M3 avec les duales utiles de M5 (chapitre 6). C'est la seule boucle de retour de la chaîne.

## 3.7 Organisation du travail

L'architecture a été pensée pour le travail en groupe autant que pour le calcul :
- **Une branche Git par module.** Chaque membre a modifié son modèle (`modules/mk_*/model.py`), son onglet d'interface (`app/onglets/mk.py`), ses tests (`tests/test_mk.py`) et son chapitre. Les fichiers communs (`core/`, schéma de la base) restent sous la responsabilité de l'intégrateur.
- **Relecture avant fusion.** Chaque pull request est relue par un autre membre, avec l'exigence que `pytest` passe. `main` reste toujours exécutable.
- **Développement indépendant.** Les modules sont importés de façon paresseuse (`registre()`) : un module en cours de développement ne bloque pas les autres. Un onglet d'interface absent affiche « à compléter » au lieu de faire planter l'application.
- **Jeux de données à deux tailles.** Le jeu `mini` (8 sites) sert aux tests automatiques et se résout en quelques millisecondes ; le jeu `normale` (25 sites) sert aux résultats du rapport.
