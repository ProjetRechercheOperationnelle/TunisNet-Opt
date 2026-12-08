# 4. Architecture de l'application et interface

## 4.1 Architecture

L'application est écrite avec **Streamlit**. Elle lit et écrit uniquement dans la base commune : les modèles ne dépendent pas de l'interface.

| Couche | Contenu |
|---|---|
| Routeur (`app/Accueil.py`) | navigation entre les 5 pages, en trois sections : Vue d'ensemble, Optimisation, Analyse |
| Pages (`app/vues/`) | tableau de bord, chaîne complète, modules, scénarios, valeurs duales |
| Onglets des modules (`app/onglets/m1.py` … `m7.py`) | un fichier par module : paramètres, bouton Résoudre, indicateurs, carte, graphiques, table, export |
| Composants (`app/components/`) | charte graphique commune, cartes Folium de Tunis, graphiques Plotly, indicateurs, export Excel |
| Données (`core/`) | base SQLite, enchaînement des modules, scénarios, valeurs duales |

## 4.2 Interface

![Tableau de bord](../figures/ihm_1_tableau_de_bord.png)

*Figure 4.1. Tableau de bord : état des 7 modules, indicateurs clés, carte du réseau (stations, fibre de M3, secours de M4) et schéma des échanges.*

![Chaîne complète](../figures/ihm_2_chaine.png)

*Figure 4.2. Chaîne complète : le scénario est choisi, la chaîne se lance en un clic, puis le statut et les indicateurs de chaque module s'affichent. Export Excel.*

![Page Modules](../figures/ihm_3_modules.png)

*Figure 4.3. Page Modules (ici M1) : fiche du module, paramètres, bouton Résoudre, indicateurs, carte des sites et graphique de charge.*

![Page Scénarios](../figures/ihm_4_scenarios.png)

*Figure 4.4. Scénarios : lancement, création, puis comparaison de trois scénarios avec les écarts relatifs à la référence.*

![Page Valeurs duales](../figures/ihm_5_duales.png)

*Figure 4.5. Valeurs duales : ressources limitantes, carte, carte de chaleur, et tableau des ressources à renforcer en priorité, avec leur valeur en DT par jour.*
