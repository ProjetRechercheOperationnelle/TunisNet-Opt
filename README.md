# TunisNet-Opt
<<<<<<< HEAD

Aide à la décision pour planifier un réseau mobile 4G/5G sur le Grand Tunis : 7 modules d'optimisation Gurobi interconnectés par une base SQLite commune, et une IHM Streamlit.

| Module | Problème | Classe | Chaîne | Responsable |
|---|---|---|---|---|
| M1 | Antennes et affectation des abonnés | PLNE | Principale | Membre 1 |
| M2 | Fréquences avec coût fixe des canaux | PLM | Principale | Membre 2 |
| M3 | Backbone fibre sur 2 phases | PLM | Principale | Membre 3 |
| M4 | Sécurisation contre la coupure d'un lien | PLM | Complémentaire | Membre 4 |
| M5 | Routage avec QoS et revenu | PL | Principale | Membre 5 |
| M6 | Énergie des sites avec batteries | PL | Complémentaire | Membre 6 |
| M7 | Tournée de maintenance | PLNE | Complémentaire | Membre 7 |

## 1. Avant d'installer : vérifiez ce que vous avez déjà

Inutile de tout réinstaller. Réutilisez un Python existant (3.11 à 3.13 : Python global, Anaconda ou autre) ; un venv est **facultatif**.

```bash
python --version
python -m pip list        # comparez avec requirements/*.txt
python -c "import gurobipy as gp; print(gp.gurobi.version())"
```

Sous Windows, si `python` ouvre le Microsoft Store, appelez votre interpréteur par son chemin complet (par exemple `D:\anaconda\python.exe`). Pour ne pas remplir le disque C:, installez dans un Python situé sur un autre disque et redirigez le cache pip :

```powershell
$env:PIP_CACHE_DIR = "D:\pip-cache"
python -m pip install --dry-run -r requirements.txt   # montre ce qui manque, sans rien installer
```

## 2. Qui installe quoi

Les dépendances sont découpées par étape et par module dans `requirements/`. `requirements.txt` les inclut toutes.

| Fichier | Paquets | Pour qui |
|---|---|---|
| `requirements/01-solveur.txt` | gurobipy | tous les modules |
| `requirements/02-donnees.txt` | pandas, numpy, openpyxl, pyyaml | core/, générateur, tous les modules |
| `requirements/03-graphes.txt` | networkx | M2, M4 |
| `requirements/04-ihm.txt` | streamlit, streamlit-folium, folium, plotly | IHM (Membre 7) et onglet de chaque module |
| `requirements/05-tests.txt` | pytest | tests |

| Besoin | Commande |
|---|---|
| Tout | `pip install -r requirements.txt` |
| Coder M1, M3, M5, M6 ou M7 | `pip install -r requirements/01-solveur.txt -r requirements/02-donnees.txt` |
| Coder M2 ou M4 | idem + `-r requirements/03-graphes.txt` |
| Générateur ou loader seul | `pip install -r requirements/02-donnees.txt` |
| Travailler sur l'IHM | `pip install -r requirements/02-donnees.txt -r requirements/04-ihm.txt` |
| Lancer les tests | ajouter `-r requirements/05-tests.txt` |

`pip` n'installe que ce qui manque ; les paquets déjà présents ne sont pas retéléchargés.

## 3. Licence Gurobi

`pip install gurobipy` donne une licence limitée à 2 000 variables, insuffisante pour M4 et M5. Chaque membre prend sa licence académique (WLS Academic sur [portal.gurobi.com](https://portal.gurobi.com)) et place `gurobi.lic` dans son dossier personnel, ou indique son emplacement avec la variable `GRB_LICENSE_FILE`. Test :

```bash
python -c "import gurobipy as gp; m = gp.Model(); m.addVars(3000); m.optimize()"
```

`gurobi.lic` ne doit **jamais** être poussé sur Git.

## 4. Lancer le projet

```bash
python generator/generate_data.py --taille normale    # data/raw/*
python -m core.loader                                 # data/tunisnet.db
python -m pytest -q
python -m streamlit run app/Accueil.py                # http://localhost:8501
```

## 5. Structure

```
config/settings.yaml      chemins, graine, tailles, limites du solveur
requirements/             dépendances par étape et par module
data/raw/                 fichiers d'entrée générés (CSV, JSON, XLSX)
generator/                générateur synthétique (Membre 1)
core/                     db (schéma SQLite), loader, base_module (contrat), duales, pipeline, scenarios
modules/mX_*/model.py     un module = une classe qui hérite de OptimModule
app/                      Accueil.py + pages/ (Chaîne, Modules, Scénarios, Duales) + components/
tests/                    test_structure, test_m1..m7, test_pipeline, fixtures/
rapport/                  plan et figures
```

### Contrat d'un module

```python
class MXNom(OptimModule):
    nom, type_pl, principal
    def charger_entrees(self): ...   # self.db.lire(...), self.db.parametres()
    def construire(self): ...        # self.model = gp.Model(...)
    def ecrire_sorties(self): ...    # self.db.ecrire_sortie("out_mX", df, self.scenario_id)
    def kpis(self): ...              # [{"nom", "valeur", "unite"}]
```

`resoudre()` et `executer()` sont fournis : statuts Gurobi, IIS si infaisable, journal `runs`. Aucune donnée codée en dur dans un module. Le schéma des tables (`core/db.py`) ne change qu'avec l'accord du Membre 2.

## 6. Règles Git

- `main` reste exécutable ; personne ne pousse directement dessus.
- Une branche par module ou tâche (`m1-antennes`, `ihm-socle`, `rapport`...).
- Avant une pull request : `git pull origin main`, puis `pytest -q`.
- Chaque pull request est relue par un autre membre ; le Membre 4 fusionne.
- Commits courts : `M3: ajoute la contrainte d'irréversibilité`.
=======
Nous construisons TunisNet-Opt, une suite d'aide à la décision qui planifie un réseau mobile 4G/5G sur le Grand Tunis, de l'implantation des antennes jusqu'au partage de la bande passante. Sept modules d'optimisation (un par membre) s'enchaînent : les résultats de chacun deviennent les paramètres du suivant, via une base de données commune.
>>>>>>> e3a75b66cb89c284c6fc9fd05c031085002e7fa6
