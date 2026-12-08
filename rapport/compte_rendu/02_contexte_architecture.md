# 2. Domaine, problématique et architecture globale

## 2.1 Domaine

Un opérateur mobile qui déploie un réseau 4G/5G prend des décisions à trois horizons :
- **stratégique** : où installer les antennes, quel réseau de fibre construire ;
- **tactique** : quelles fréquences attribuer, quels liens de secours ajouter ;
- **opérationnel** : comment acheminer le trafic, gérer l'énergie des sites, organiser la maintenance.

Ces décisions sont liées : le nombre d'antennes fixe la demande que la fibre doit transporter, et les fréquences fixent la capacité que le routage peut utiliser. Nous étudions ce problème sur le **Grand Tunis** : 4 gouvernorats, 48 délégations et 2,9 millions d'habitants (recensement de 2024). Les données sont générées à partir de la géographie et de la population réelles, puis chargées depuis des fichiers CSV, Excel et JSON.

## 2.2 Problématique

> **Comment planifier un réseau mobile de bout en bout, des antennes jusqu'à la maintenance, de façon que chaque décision tienne compte des précédentes, et mesurer l'effet d'un changement de budget, de coûts, de demande ou d'une panne ?**

Un modèle unique serait énorme et mêlerait des horizons incompatibles. Nous utilisons donc **une chaîne de 7 modèles**, chacun dans la classe adaptée à sa décision, reliés par une **base de données commune**. Tous sont résolus avec Gurobi.

| Module | Décision | Classe | Chaîne |
|---|---|---|---|
| M1 Antennes | sites à ouvrir, rattachement des zones d'abonnés | PLNE | principale |
| M2 Fréquences | canaux radio par site, en limitant les interférences | PLM | principale |
| M3 Backbone | liens de fibre et capacités, sur deux phases | PLM | principale |
| M4 Sécurisation | liens de secours contre la coupure d'une fibre | PLM | complémentaire |
| M5 Routage | acheminement du trafic avec garantie de latence | PL | principale |
| M6 Énergie | achats d'électricité et batteries sur une journée | PL | complémentaire |
| M7 Maintenance | tournée d'un technicien vers les sites prioritaires | PLNE | complémentaire |

## 2.3 Architecture globale

Les modules ne s'appellent jamais entre eux. Chacun **lit ses entrées dans la base SQLite commune et y écrit ses sorties**, sous l'identifiant du scénario calculé. La base contient 12 tables d'entrée, une table de sortie par module, un journal des exécutions et la liste des scénarios.

![Schéma d'interconnexion des modules](../figures/architecture_flux.png)

*Figure 2.1. Schéma d'interconnexion. Chaque flèche est une table de la base : le module cible lit ce que le module source a écrit. La flèche pointillée est la rétroaction M5 → M3 : les valeurs duales de M5 corrigent le coût de capacité de M3.*

**Enchaînement.** Un scénario de planification lance M1 → M7. Un scénario de panne gèle le réseau de référence et lance M1 (réaffectation) → M5 → M6 → M7.

**Règles d'infaisabilité.**

| Module qui échoue | Effet |
|---|---|
| **Principal** (M1, M2, M3, M5) | La chaîne s'arrête. Gurobi calcule l'IIS, que le module traduit en message clair (contrainte en cause, donnée à modifier). |
| **Complémentaire** (M4, M6, M7) | Avertissement ; la chaîne continue sans ses résultats. |
