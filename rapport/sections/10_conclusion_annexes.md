# 10. Conclusion

TunisNet-Opt planifie un réseau mobile 4G/5G sur le Grand Tunis de bout en bout, avec **7 modèles d'optimisation** reliés par une **base commune** :
- M1 choisit 16 sites d'antennes sur 25 et couvre 88,3 % des abonnés dans le budget ;
- M2 leur attribue 4 canaux ;
- M3 construit 130 km de fibre ;
- M4 ajoute 4 liens de secours, qui protègent entièrement 9 coupures sur 19 ;
- M5 achemine 94,5 % de la demande de la phase 2 avec la garantie de latence ;
- M6 alimente les sites pour 457 DT par jour ;
- M7 organise la tournée d'un technicien.

Tous les modèles se résolvent à l'optimum en moins d'une demi-seconde, et la chaîne complète en moins d'une seconde.

Au-delà des chiffres, le projet apporte trois enseignements.

**1. Découper en modèles reliés par une base est un bon compromis.** Chaque décision est modélisée dans la classe qui lui convient (PLNE pour des choix oui/non, PLM pour un réseau à dimensionner, PL pour des flux et des énergies). Chaque modèle reste de taille raisonnable : le plus gros, M5, compte 9 408 variables. La contrepartie est l'absence d'optimum global (chapitre 9). Les règles d'infaisabilité gardent la chaîne compréhensible : un module principal qui échoue l'arrête, un module complémentaire donne un avertissement, et l'IIS est toujours traduit en clair.

**2. Les scénarios montrent comment une décision se propage.** Le budget de M1 est le levier le plus fort : il fixe la taille de toute la chaîne. Une hausse de la demande déplace le goulot d'étranglement vers la radio, pas vers la fibre. Une seule panne d'antenne modifie les rattachements, la charge radio, la consommation et la tournée (chapitre 8).

**3. Les valeurs duales disent quoi renforcer, à condition de les lire avec prudence.** Elles montrent que :
- la radio est la ressource rare (ν > 0 sur 13 stations sur 16) ;
- la fibre ne limite le trafic qu'après une coupure ;
- une batterie ne se rentabilise que sur un site exposé aux coupures d'électricité.

Il faut cependant écarter les duales dégénérées, et se rappeler qu'une duale est une valeur marginale. La rétroaction M5 → M3 donne la bonne direction : elle réorganise le backbone autour du lien saturé. Mais elle surestime le gain (chapitre 6), et la décision doit se prendre sur le coût et le revenu réellement recalculés.

L'application rend tout cela accessible sans écrire de code : tableau de bord, chaîne en un clic, un écran par module, comparaison de scénarios et lecture des duales (chapitre 7). Les perspectives les plus prometteuses sont la boucle M2 → M1, la conception conjointe du backbone et de sa sécurisation, et le passage à des scénarios stochastiques (chapitre 9).

---

# Annexes

## A. Exécution

**Prérequis.** Python 3.11 à 3.13, Gurobi 13 avec une licence académique (la licence fournie avec `pip install gurobipy` est limitée à 2 000 variables, ce qui ne suffit pas pour M4 et M5). Le fichier `gurobi.lic` se place dans le dossier personnel, ou son emplacement s'indique avec la variable `GRB_LICENSE_FILE`. Il ne doit jamais être versionné.

```bash
pip install -r requirements.txt                     # ou seulement requirements/01..05 selon le besoin
python generator/generate_data.py --taille normale  # données -> data/raw/
python -m core.loader                               # base -> data/tunisnet.db
python -m pytest -q                                 # 63 tests
python -m streamlit run app/Accueil.py              # application -> http://localhost:8501
```

**Reproduire les résultats du rapport.** Depuis l'application, ouvrir la page Chaîne complète, ou la page Scénarios pour les 7 scénarios. En Python :

```python
from core.db import init_db
from core.scenarios import lancer_scenario
db = init_db()
for s in ["S0", "P1", "P2", "P3", "D1", "D2", "D3"]:   # S0 d'abord : les pannes gèlent son réseau
    lancer_scenario(db, s)
```

L'expérience de rétroaction R1 se reproduit avec le script de la section 6.6. Le générateur est déterministe (graine 42), donc tous les chiffres du rapport se retrouvent à l'identique.

## B. Structure du dépôt

```
config/settings.yaml        chemins, graine, tailles des jeux, limites du solveur, règles de la chaîne
requirements/               dépendances par étape : solveur, données, graphes, IHM, tests
data/raw/                   12 fichiers d'entrée générés (CSV, JSON, XLSX)
generator/                  générateur synthétique (délégations et population du Grand Tunis)
core/
  db.py                     schéma SQLite, lecture et écriture
  loader.py                 chargement et contrôle de data/raw/
  base_module.py            contrat OptimModule : résolution, statuts, IIS, journal runs
  pipeline.py               enchaînement des modules, rétroaction M5 -> M3
  scenarios.py              scénarios de planification et de panne
  duales.py                 filtre des duales dégénérées
modules/m1_antennes/ … m7_maintenance/   un modèle par dossier (model.py)
app/
  Accueil.py                routeur de l'application
  vues/                     pages : tableau de bord, chaîne, modules, scénarios, duales
  onglets/                  un onglet par module (m1.py … m7.py)
  components/               interface commune, cartes, graphiques, indicateurs, export
  assets/                   logos
tests/                      63 tests et jeu de données mini (fixtures/)
rapport/                    plan, sections (un fichier par chapitre) et figures
```

## C. Tests automatiques

| Fichier | Tests | Ce qui est vérifié |
|---|---|---|
| `test_structure.py` | 3 | création de toutes les tables, écriture des sorties par scénario, contrat des modules |
| `test_m1.py` … `test_m7.py` | 50 | pour chaque module : solution optimale sur le jeu mini, contraintes respectées, sorties et indicateurs cohérents ; cas infaisables expliqués (M1 à M4) |
| `test_pipeline.py` | 2 | chaîne complète, et chaîne d'exploitation sur réseau gelé |
| `test_scenarios.py` | 4 | modifications appliquées puis restaurées, scénario personnalisé, échec de M1 qui arrête la chaîne, panne d'antenne sur le réseau de référence |
| `test_retroaction.py` | 4 | arrêt sans lien saturé, duale dégénérée ignorée, correction de k et relance de M3, M4 et M5, erreur claire |

Les 63 tests passent en un peu plus d'une minute.
