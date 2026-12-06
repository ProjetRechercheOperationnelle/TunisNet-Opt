"""Enchaînement des modules et règles d'infaisabilité.

Responsable : Membre 2.

Deux modes :
- "complete"     : planification, M1 -> M2 -> M3 -> M4 -> M5 -> M6 -> M7
- "exploitation" : réseau gelé (scénarios de panne), M1 (mode exploitation) -> M5 -> M6 -> M7

Règles : un module principal (M1, M2, M3, M5) qui échoue arrête la chaîne ;
un module complémentaire (M4, M6, M7) qui échoue donne un avertissement et la chaîne continue.
"""
from __future__ import annotations

from typing import Callable

from core.base_module import OptimModule, Resultat
from core.db import Database

ORDRE = {
    "complete": ["M1", "M2", "M3", "M4", "M5", "M6", "M7"],
    "exploitation": ["M1", "M5", "M6", "M7"],
}


def registre() -> dict[str, type[OptimModule]]:
    """Import paresseux : un module en cours de dev ne casse pas l'import des autres."""
    from modules.m1_antennes.model import M1Antennes
    from modules.m2_frequences.model import M2Frequences
    from modules.m3_backbone.model import M3Backbone
    from modules.m4_securisation.model import M4Securisation
    from modules.m5_routage.model import M5Routage
    from modules.m6_energie.model import M6Energie
    from modules.m7_maintenance.model import M7Maintenance
    return {c.nom: c for c in (M1Antennes, M2Frequences, M3Backbone, M4Securisation,
                               M5Routage, M6Energie, M7Maintenance)}


def executer_chaine(db: Database, scenario_id: str, mode: str = "complete",
                    params: dict[str, dict] | None = None,
                    progression: Callable[[str, Resultat], None] | None = None) -> list[Resultat]:
    params = params or {}
    if mode == "exploitation":
        params.setdefault("M1", {})["mode"] = "exploitation"
    classes = registre()
    resultats: list[Resultat] = []
    for nom in ORDRE[mode]:
        module = classes[nom](db, scenario_id, params.get(nom))
        r = module.executer()
        resultats.append(r)
        if progression:
            progression(nom, r)
        if not r.ok and module.principal:
            break  # arrêt de la chaîne, le message est dans `runs`
    return resultats


def retroaction_m5_m3(db: Database, scenario_id: str) -> list[Resultat]:
    """TODO (Membres 3 et 5) : ajuster k(l) de M3 avec les π de M5, relancer M3, M4, M5
    (settings: retroaction.iterations_max)."""
    raise NotImplementedError
