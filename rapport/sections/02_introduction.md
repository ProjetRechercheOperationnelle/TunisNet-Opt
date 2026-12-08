# 2. Introduction

## 2.1 Domaine

Un opérateur mobile qui déploie un réseau 4G/5G prend des décisions à des horizons très différents :
- **stratégiques**, pour plusieurs années : où installer les antennes, quel réseau de fibre construire pour les relier au cœur du réseau ;
- **tactiques**, pour plusieurs mois : quelles fréquences attribuer à chaque antenne, quels liens de secours ajouter pour survivre à une coupure ;
- **opérationnelles**, au jour le jour : comment acheminer le trafic, quand acheter l'électricité et utiliser les batteries, quels sites un technicien doit visiter en priorité.

Ces décisions sont **liées**. Le nombre d'antennes fixe la demande que la fibre doit transporter. Le réseau de fibre fixe ce qui peut être protégé. Les fréquences fixent la capacité radio que le routage peut utiliser. Une décision prise trop tôt, ou sans regarder la suivante, coûte cher plus loin dans la chaîne.

Nous étudions ce problème sur le **Grand Tunis** : les gouvernorats de Tunis, Ariana, Ben Arous et Manouba, soit 48 délégations et 2,9 millions d'habitants (recensement de 2024). Faute de données d'opérateur publiques, les données sont générées à partir de la géographie et de la population réelles (chapitre 4).

## 2.2 Problématique

> **Comment planifier un réseau mobile de bout en bout, de l'implantation des antennes jusqu'à la tournée de maintenance, de façon que chaque décision tienne compte des précédentes, et que l'on puisse mesurer l'effet d'un changement de budget, de coûts, de demande ou d'une panne ?**

Un modèle unique couvrant tout serait énorme : il mêlerait des milliers de variables binaires et des horizons de temps incompatibles (années, heures). Nous faisons donc le choix inverse : **une chaîne de 7 modèles**, chacun de taille raisonnable et de la classe la mieux adaptée à sa décision, reliés par une **base de données commune** où chaque modèle lit les décisions des précédents.

## 2.3 Objectifs

1. **Modéliser** les 7 décisions comme des programmes mathématiques complets (PL, PLM ou PLNE), et les résoudre à l'optimum avec Gurobi.
2. **Enchaîner** les modèles avec des règles claires : ordre de résolution, échec d'un module principal ou complémentaire, explication des infaisabilités.
3. **Exploiter les valeurs duales** des modèles linéaires pour dire quelle ressource limite vraiment le réseau, et renvoyer cette information à la conception du backbone (rétroaction M5 → M3).
4. **Comparer des scénarios** de planification (budget, coûts, demande) et de panne (antenne, fibre, électricité).
5. **Rendre l'ensemble utilisable** par un décideur, sans écrire de code, à travers une application web.

## 2.4 Les 7 modules

| Module | Décision | Horizon | Classe | Chaîne |
|---|---|---|---|---|
| M1 Antennes | sites à ouvrir, rattachement des zones d'abonnés | stratégique | PLNE | principale |
| M2 Fréquences | canaux radio par site, en limitant les interférences | tactique | PLM | principale |
| M3 Backbone | liens de fibre et capacités, sur deux phases | stratégique | PLM | principale |
| M4 Sécurisation | liens de secours contre la coupure d'une fibre | tactique | PLM | complémentaire |
| M5 Routage | acheminement du trafic avec garantie de latence | opérationnel | PL | principale |
| M6 Énergie | achats d'électricité et batteries sur une journée | opérationnel | PL | complémentaire |
| M7 Maintenance | tournée d'un technicien vers les sites prioritaires | opérationnel | PLNE | complémentaire |

Les modules **principaux** construisent le réseau et y font passer le trafic : si l'un d'eux échoue, la chaîne s'arrête. Les modules **complémentaires** améliorent un réseau qui existe déjà : leur échec donne un avertissement, et la chaîne continue.

## 2.5 Démarche et outils

- **Solveur** : Gurobi 13 (licence académique), appelé depuis Python avec `gurobipy`.
- **Données** : générateur synthétique déterministe (graine fixe), chargé dans une base **SQLite** commune.
- **Code** : un module = une classe qui respecte un contrat commun (`OptimModule`). L'enchaînement, les scénarios et les duales sont des services partagés (`core/`).
- **Interface** : application **Streamlit** (cartes Folium, graphiques Plotly).
- **Qualité** : 63 tests automatiques (`pytest`) ; une branche Git par module, relue avant fusion.

## 2.6 Plan du rapport

- Le **chapitre 3** décrit l'architecture : la base commune, le contrat des modules, l'enchaînement et les règles d'infaisabilité.
- Le **chapitre 4** présente les données.
- Le **chapitre 5** consacre une section à chaque module : problème, modèle complet, classe, taille et résultats sur le scénario de référence.
- Le **chapitre 6** exploite les valeurs duales et mesure l'effet de la rétroaction M5 → M3.
- Le **chapitre 7** présente l'application.
- Le **chapitre 8** compare les scénarios de planification et de panne.
- Le **chapitre 9** discute les limites et les perspectives.
- Le **chapitre 10** conclut, et les annexes expliquent comment tout réexécuter.
