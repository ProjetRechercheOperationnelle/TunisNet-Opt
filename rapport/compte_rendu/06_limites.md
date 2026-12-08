# 6. Limites et perspectives

## 6.1 Limites

- **Données synthétiques.** La géographie et la population sont réelles, mais les coûts et les paramètres radio sont des ordres de grandeur. Les résultats servent à comparer des décisions, pas à dimensionner un réseau réel.
- **Chaîne séquentielle.** Chaque module prend les décisions des précédents comme fixes : il n'y a pas d'optimum global. La seule boucle de retour (M5 → M3) donne la bonne direction, mais surestime le gain.
- **Simplifications des modèles.**
  - M1 : une zone rattachée à un seul site ; portée en disque.
  - M2 : interférences par paires, sans cumul.
  - M3 : capacité continue, alors qu'elle s'achète par paliers.
  - M4 : une seule coupure à la fois.
  - M5 : latence garantie en moyenne par station.
  - M6 : une journée type de 6 créneaux.
  - M7 : un seul technicien, sans fenêtres horaires.
- **Pannes isolées.** Un seul aléa à la fois, sans probabilité d'occurrence.
- **Application.** Base locale à un seul utilisateur ; calcul bloquant pendant la résolution.

## 6.2 Perspectives

| Priorité | Amélioration | Intérêt |
|---|---|---|
| 1 | Boucle M2 → M1 : interdire les paires de sites trop proches | réduit les interférences dès la référence (30 conflits sur S0) |
| 2 | Plafonner la rétroaction M5 → M3 à la plage de validité des duales | corrige la surestimation du gain |
| 3 | Conception conjointe du backbone et de sa sécurisation (M3 + M4) | la sécurisation coûte près de la moitié du backbone (1,76 contre 3,75 M DT) |
| 4 | Scénarios stochastiques, pondérés par la probabilité des pannes | concevoir le réseau au moindre coût attendu |
| 5 | Données d'opérateur réelles | dimensionner un vrai réseau |

Plusieurs améliorations (chemin unique dans M5, paliers dans M3) transformeraient un PL en PLNE, ce qui ferait perdre les valeurs duales. Nous avons délibérément gardé M5 et M6 linéaires pour pouvoir dire **quelle ressource renforcer et combien elle rapporte**.
