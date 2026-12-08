# 7. Application et IHM

*Rédaction : Membre 7. Code : `app/` (routeur `Accueil.py`, pages `vues/`, onglets des modules `onglets/`, composants `components/`), thème `.streamlit/config.toml`.*

L'application rend les 7 modèles utilisables sans écrire de code. Elle permet de paramétrer et résoudre chaque module, d'enchaîner la chaîne complète, de lancer et comparer des scénarios, et de lire les valeurs duales. Elle est écrite avec **Streamlit** et lit et écrit uniquement dans la base commune SQLite. Les modules n'ont donc jamais besoin de connaître l'interface.

```
D:\anaconda\python.exe -m streamlit run app/Accueil.py
```

## 7.1 Architecture

| Couche | Fichiers | Rôle |
|---|---|---|
| Routeur | `app/Accueil.py` | déclare les 5 pages, leurs titres, icônes et sections (`st.navigation`), affiche le logo |
| Pages | `app/vues/1_Accueil.py` … `5_Duales.py` | une page par usage : tableau de bord, chaîne, modules, scénarios, duales |
| Onglets des modules | `app/onglets/m1.py` … `m7.py` | une fonction `afficher(db)` par module : formulaire, résolution, résultats |
| Composants | `app/components/` | interface commune (`ui.py`), cartes (`cartes.py`), graphiques (`graphiques.py`), indicateurs (`kpi.py`), export (`export.py`) |
| Données | `core/db.py` | lecture et écriture de la base : tables d'entrée, `out_m1` … `out_m7`, `runs`, `scenarios` |

Trois choix d'architecture méritent d'être justifiés :
- **Un fichier par module.** La page Modules charge dynamiquement `app/onglets/m<k>.py`. Chaque membre du groupe n'a modifié que son propre fichier, ce qui a évité les conflits Git entre les 7 branches. Un onglet absent affiche « Onglet à compléter » au lieu de faire planter la page.
- **La base comme seule interface.** Une page ne lit jamais les variables Gurobi. Elle lit les tables `out_mk` et `runs` que chaque module écrit à la fin de sa résolution. On peut ainsi afficher un résultat calculé la veille, ou par un autre membre, sans relancer le modèle.
- **Pages dans `app/vues/` et non `app/pages/`.** Si un dossier `pages/` se trouve à côté du script principal, Streamlit passe dans son ancien mode multipage et ignore la navigation déclarée dans `Accueil.py`.

## 7.2 Les pages

### Tableau de bord

![Tableau de bord](../figures/ihm_1_tableau_de_bord.png)

*Figure 7.1. Tableau de bord du scénario S0. En haut, l'état des 7 modules : classe du modèle, statut, rôle et temps de résolution, avec un bouton « Ouvrir » vers le module. Au milieu, les indicateurs clés de chaque module. En bas, la carte de synthèse du réseau et le schéma des échanges entre modules.*

La page d'accueil répond à la question « où en est le réseau ? » sans aucun clic. Ses éléments, de haut en bas :
- **les cartes d'état des modules**, colorées selon le dernier statut (optimal, limite de temps, infaisable, erreur, non lancé). Le bouton « Ouvrir » mène directement au module concerné ;
- **8 indicateurs clés**, un par module, plus le temps de calcul total de la chaîne (0,7 s pour S0) ;
- **une carte de synthèse**, qui superpose les résultats de quatre modules :
  - les stations ouvertes par M1, en vert, ou en rouge si une coupure de fibre les prive de trafic d'après M4 ;
  - la fibre de M3, en noir ;
  - les secours de M4, en orange pointillé ;
- **le schéma des échanges** : chaque flèche est une table de la base, et la flèche pointillée est la rétroaction M5 → M3 (chapitre 6). Les modules y sont colorés selon leur statut, ce qui montre immédiatement où la chaîne s'est arrêtée.

Pour un scénario de panne, la carte reprend le backbone du scénario de référence, puisque M3 et M4 n'y sont pas relancés.

### Chaîne complète

![Chaîne complète](../figures/ihm_2_chaine.png)

*Figure 7.2. Page Chaîne complète. On choisit le scénario, la page affiche son type et l'ordre des modules, et un seul bouton lance le calcul. Les indicateurs de chaque module sont rangés dans des onglets.*

La page **Chaîne complète** lance tous les modules d'un scénario dans l'ordre (M1 → M7, ou M1 → M5 → M6 → M7 pour une panne). Pendant le calcul, une barre de progression et un journal affichent le statut de chaque module dès qu'il est résolu. Un module principal qui échoue arrête la chaîne, avec son message d'erreur. Un module complémentaire qui échoue donne un avertissement, et la chaîne continue. Les résultats s'exportent en un seul fichier Excel.

### Modules

![Page Modules, M1](../figures/ihm_3_modules.png)

*Figure 7.3. Page Modules, module M1 : fiche du module (rôle, entrées, sorties, dernier run), paramètres, bouton Résoudre, puis indicateurs, carte des sites et de leurs portées, et graphique de charge.*

Un sélecteur en haut de page choisit le module. **Seul le module choisi est construit**. Dans la première version, les 7 onglets, avec leurs cartes, étaient tous calculés à chaque clic, et la page mettait plusieurs secondes à répondre.

Les 7 onglets suivent le même parcours, pour que l'utilisateur n'ait à l'apprendre qu'une fois :
1. **fiche du module** : classe du modèle, rôle, entrées et sorties, statut et date du dernier calcul ;
2. **paramètres** pré-remplis avec les valeurs de la base (budget, marge, coupures…), puis bouton **Résoudre** ;
3. **statut** : solution optimale, solution à la limite de temps (avec un avertissement), ou infaisabilité. En cas d'infaisabilité, le message traduit en clair l'IIS calculé par Gurobi : la contrainte responsable et la donnée à modifier ;
4. **indicateurs**, puis **carte** et **graphiques** propres au module ;
5. **table des résultats** (dans un volet repliable) et **export Excel**.

### Scénarios

![Page Scénarios](../figures/ihm_4_scenarios.png)

*Figure 7.4. Page Scénarios : liste des scénarios et de leurs modifications, lancement groupé, création d'un scénario de planification, puis comparaison de S0, P1 et P3 (statuts des modules et indicateurs, avec l'écart relatif à la référence).*

La page **Scénarios** :
- lance plusieurs scénarios d'un coup ;
- permet d'en créer de nouveaux en composant des modifications des données (multiplier un paramètre, une colonne…) ;
- compare jusqu'à 3 scénarios côte à côte, avec l'écart en pourcentage par rapport au premier.

Les indicateurs qui sont du texte (comme l'heure de retour au dépôt de M7) sont affichés, mais exclus du calcul des écarts. C'est cette page qui a produit les tableaux du chapitre 8.

### Valeurs duales

![Page Valeurs duales](../figures/ihm_5_duales.png)

*Figure 7.5. Page Valeurs duales, onglet M5 (scénario S0) : nombre de ressources limitantes, carte (stations orange limitées par la radio, violette bloquée par la latence), carte de chaleur de ν par station et par créneau, et tableau « À renforcer en priorité ».*

La page **Valeurs duales** traduit les duales de M5 et M6 en recommandations : quelle ressource renforcer, et combien cela rapporterait en DT par jour. Seules les duales non dégénérées sont comptées (section 6.2). Un troisième onglet lance la rétroaction M5 → M3 et affiche son historique, itération par itération.

## 7.3 Choix d'ergonomie

| Principe | Mise en œuvre |
|---|---|
| **Navigation par usage** | Barre latérale en trois sections (Vue d'ensemble, Optimisation, Analyse) avec une icône par page, plutôt qu'une liste de fichiers. |
| **Un code couleur unique** | Le même jeu de statuts (`ui.STATUTS`) colore les cartes d'état, les pastilles, le schéma et la page Chaîne. Le statut est toujours **écrit** à côté de la couleur, pour rester lisible par un daltonien ou en impression noir et blanc. |
| **Guider plutôt que planter** | Un écran vide explique quoi faire : « Ce scénario n'a pas encore été calculé : cliquez sur Exécuter la chaîne. » Un prérequis manquant donne un avertissement qui nomme le module à résoudre d'abord (par exemple « résoudre d'abord M1, M2 et M3 » dans M5). |
| **Lire avant d'agir** | Les paramètres sont pré-remplis avec les valeurs de la base, et chaque indicateur technique a une bulle d'aide (borne PL, écart d'intégralité, duales). |
| **Chiffres à la française** | Espace insécable comme séparateur de milliers, virgule décimale dans le rapport, unités (DT, Mbps, kWh, %) toujours affichées. |
| **Charte graphique** | Thème clair à dominante rouge (`#C8102E`) dans `.streamlit/config.toml`, logo, bandeau de titre identique sur chaque page, cartes à coins arrondis. Le gabarit Plotly « tunisnet » donne la même palette et la même typographie à tous les graphiques. |
| **Rapidité** | Un seul module construit à la fois. Les cartes qui ne servent qu'à lire ne renvoient aucune donnée au serveur (`returned_objects=[]`), ce qui évite de relancer la page à chaque déplacement de la carte. |
| **Tout s'exporte** | Chaque onglet, la page Chaîne et la comparaison de scénarios ont un bouton d'export Excel. |

## 7.4 Robustesse et validation

- **Erreurs isolées.** Chaque résolution passe par `OptimModule.executer`, qui intercepte les exceptions, journalise le statut dans `runs` et renvoie un message lisible. Une erreur dans un module s'affiche dans sa carte d'état, sans faire tomber l'application.
- **Infaisabilité expliquée.** Quand Gurobi déclare un modèle infaisable, l'IIS est calculé et chaque module le traduit (`expliquer_iis`). Le message nomme la contrainte en cause et la donnée à relâcher, par exemple le budget de M1 ou la capacité d'un lien de M3.
- **Pas d'effet de bord.** Un scénario modifie les tables d'entrée le temps du calcul, puis les restaure, même en cas d'erreur (chapitre 8).
- **Tests.** La suite `pytest` (63 tests) couvre les modèles, la chaîne complète et la chaîne d'exploitation, les scénarios et la rétroaction. L'interface a été vérifiée sans navigateur avec `streamlit.testing.v1.AppTest` : chaque page est ouverte et les 7 modules sont sélectionnés tour à tour, sur une copie de la base, sans aucune exception. Les captures de ce chapitre ont été prises sur une base où les 7 scénarios sont calculés.

## 7.5 Limites

- **Un seul utilisateur à la fois.** La base SQLite est locale, et deux personnes qui lancent un calcul en même temps écriraient dans les mêmes tables. Un déploiement partagé demanderait une base serveur (PostgreSQL) et une file de calculs.
- **Calcul bloquant.** Pendant une résolution, la page attend la fin du calcul. C'est sans conséquence ici, puisque chaque modèle se résout en moins d'une seconde, mais ce serait gênant pour des instances plus grandes.
- **Cartes en ligne.** Le fond de carte vient d'OpenStreetMap et demande une connexion Internet. Hors ligne, les stations et les liens restent affichés, sur fond gris.
- **Rétroaction limitée à la planification.** Le lien coupé de l'expérience R1 (chapitre 6) ne peut pas encore être imposé à M5 depuis la page Scénarios.
