# Livraison M2 : allocation des fréquences (Membre 2)

Ce zip contient tout le travail sur **M2 · Fréquences avec coût fixe des canaux**. Il a déjà été testé. Tu n'as rien à installer ni à vérifier : il suffit de copier les fichiers dans le dépôt et de pousser.

## 1. Cloner le dépôt et créer la branche

```
git clone https://github.com/ProjetRechercheOperationnelle/TunisNet-Opt.git
cd TunisNet-Opt
git switch -c M2-frequences
```

## 2. Copier les fichiers

| Fichier du zip | Où le mettre dans `TunisNet-Opt/` | Action |
|---|---|---|
| `modules/m2_frequences/model.py` | `modules/m2_frequences/model.py` | **remplacer** le fichier existant |
| `tests/test_m2.py` | `tests/test_m2.py` | **remplacer** le fichier existant |
| `app/onglets/m2.py` | `app/onglets/m2.py` | ajouter (nouveau fichier) |
| `rapport/sections/05_2_m2_frequences.md` | `rapport/sections/05_2_m2_frequences.md` | ajouter (nouveau fichier) |
| `rapport/figures/m2_graphe_interference.png` | `rapport/figures/m2_graphe_interference.png` | ajouter (nouveau fichier) |

Les dossiers du zip ont la même structure que le dépôt. Le plus simple est donc de copier les dossiers `modules`, `tests`, `app` et `rapport` du zip dans `TunisNet-Opt/`, puis d'accepter de remplacer les 2 fichiers existants.

Ne copie pas `LISEZMOI_M2.md` dans le dépôt.

## 3. Pousser sur GitHub

```
git add modules/m2_frequences/model.py tests/test_m2.py app/onglets/m2.py rapport/sections/05_2_m2_frequences.md rapport/figures/m2_graphe_interference.png
git commit -m "M2 fréquences : modèle PLM, onglet, tests, chapitre du rapport"
git push -u origin M2-frequences
```

Ensuite, sur GitHub, ouvre une pull request de `M2-frequences` vers `main`.

## 4. À connaître pour l'oral

Le chapitre `rapport/sections/05_2_m2_frequences.md` explique tout le module. Les points clés :
- **Le modèle.** Il a trois familles de variables :
  - a (station × canal), binaire ;
  - v (canal activé), binaire ;
  - s (conflit modéré), continue.

  Le mélange de variables binaires et continues en fait un **PLM**.
- **Le nombre de canaux de chaque station** : max(1, min(⌈demande / 300 Mbps⌉, n_max)). La demande vient de M1.
- **Les contraintes d'interférence.** À moins de d_h = 3 km, deux stations ne peuvent utiliser ni le même canal ni deux canaux voisins. Entre d_h et d_s = 5,5 km, partager un canal est permis mais pénalisé.
- **Le compromis.** Un conflit modéré coûte au plus 9 100 DT, alors qu'un canal en plus coûte au moins 64 000 DT. M2 préfère donc partager des canaux : en référence, il active 4 canaux, paie 194 000 DT de licences et accepte 30 conflits.
- **L'infaisabilité.** Avec d_h = 5 km, deux stations voisines qui demandent 4 canaux chacune ont besoin de 4 + 1 + 4 = 9 canaux, en comptant le canal de garde entre elles, pour un spectre de 8. Le message d'erreur vient de l'IIS calculé par Gurobi (fonction `expliquer_iis`).
- **Ce qui part vers les autres modules.** La table `out_m2` contient le nombre de canaux et la capacité radio de chaque station. M5 l'utilise comme plafond radio et M6 pour calculer la consommation électrique.
