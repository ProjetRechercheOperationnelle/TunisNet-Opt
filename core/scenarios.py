"""Scénarios de planification et de panne.

Responsable : Membre 3.

Un scénario = un type + une liste de modifications (`modifs`), appliquées à une copie
des entrées, sans toucher aux fichiers de data/raw/.
- planification : appliquer les modifs puis chaîne complète
- panne         : geler le réseau de la référence, appliquer la panne, exploitation seule
"""
from __future__ import annotations

# Les 6 scénarios du rapport (section 6.1 de la doc). Format des modifs à figer en équipe.
SCENARIOS_PREDEFINIS = {
    "S0": {"type": "reference", "description": "Données par défaut", "modifs": []},
    "P1": {"type": "planification", "description": "Budget de M1 -30 %",
           "modifs": [{"table": "parametres", "cle": "budget", "facteur": 0.7}]},
    "P2": {"type": "planification", "description": "Coûts d'installation et de fibre x1,3",
           "modifs": [{"table": "sites_candidats", "colonne": "cout_install", "facteur": 1.3},
                      {"table": "liens_candidats", "colonne": "cout_fixe", "facteur": 1.3},
                      {"table": "liens_candidats", "colonne": "cout_capa", "facteur": 1.3}]},
    "P3": {"type": "planification", "description": "Demande x1,3 et croissance phase 2 plus forte",
           "modifs": [{"table": "zones_demande", "colonne": "nb_users", "facteur": 1.3},
                      {"table": "periodes", "colonne": "croissance", "t": 2, "facteur": 1.2}]},
    "D1": {"type": "panne", "description": "Panne d'une antenne", "modifs": [{"panne_site": None}]},
    "D2": {"type": "panne", "description": "Coupure d'une fibre", "modifs": [{"coupure_lien": None}]},
    "D3": {"type": "panne", "description": "Coupure d'électricité 8 h sur une délégation",
           "modifs": [{"coupure_electrique": {"delegation": None, "duree_h": 8}}]},
}


def appliquer_modifs(db, scenario_id: str, modifs: list[dict]) -> None:
    """TODO Membre 3."""
    raise NotImplementedError


def lancer_scenario(db, scenario_id: str) -> list:
    """TODO Membre 3 : planification -> pipeline 'complete', panne -> 'exploitation'."""
    raise NotImplementedError
