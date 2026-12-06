"""Contrat commun des 7 modules d'optimisation.

Chaque module hérite de OptimModule et implémente :
    charger_entrees()  -> lit les tables d'entrée et les sorties amont via self.db
    construire()       -> crée self.model (gp.Model), variables, objectif, contraintes
    ecrire_sorties()   -> écrit sa table out_mX via self.db.ecrire_sortie(...)
    kpis()             -> [{"nom": ..., "valeur": ..., "unite": ...}]

resoudre() et executer() sont communs : gestion des statuts Gurobi, IIS en cas
d'infaisabilité, journal `runs`. Aucune donnée codée en dur dans un module.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import gurobipy as gp
from gurobipy import GRB

from core.config import settings
from core.db import Database

# Statuts normalisés écrits dans `runs.statut`
OPTIMAL = "optimal"
LIMITE_AVEC_SOLUTION = "limite_temps_solution"
LIMITE_SANS_SOLUTION = "limite_temps_sans_solution"
INFAISABLE = "infaisable"
ERREUR = "erreur"
STATUTS_OK = {OPTIMAL, LIMITE_AVEC_SOLUTION}


@dataclass
class Resultat:
    module: str
    statut: str
    objectif: float | None = None
    gap: float | None = None
    temps_s: float | None = None
    message: str = ""
    iis: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.statut in STATUTS_OK

    def as_dict(self) -> dict:
        return self.__dict__ | {"ok": self.ok}


class OptimModule(ABC):
    nom = "M?"
    type_pl = "PL | PLNE | PLM"
    titre = ""
    principal = True  # chaîne principale (M1, M2, M3, M5) ou complémentaire (M4, M6, M7)

    def __init__(self, db: Database, scenario_id: str, params: dict | None = None):
        self.db = db
        self.scenario_id = scenario_id
        self.params = params or {}
        self.model: gp.Model | None = None
        self.resultat: Resultat | None = None

    # --- à implémenter par chaque module ---------------------------------
    @abstractmethod
    def charger_entrees(self) -> None: ...

    @abstractmethod
    def construire(self) -> None: ...

    @abstractmethod
    def ecrire_sorties(self) -> None: ...

    @abstractmethod
    def kpis(self) -> list[dict]: ...

    def expliquer_iis(self, contraintes: list[str]) -> str:
        """Traduit les contraintes de l'IIS en message clair. À surcharger par module
        (ex. « budget insuffisant pour couvrir deux fois les zones sensibles »)."""
        apercu = ", ".join(contraintes[:10]) + (" ..." if len(contraintes) > 10 else "")
        return f"{self.nom} infaisable. Contraintes en conflit : {apercu}"

    # --- commun ----------------------------------------------------------
    def resoudre(self, time_limit: float | None = None, mip_gap: float | None = None) -> Resultat:
        if self.model is None:
            raise RuntimeError(f"{self.nom} : appeler construire() avant resoudre().")
        conf = settings()["solveur"]
        m = self.model
        m.Params.TimeLimit = time_limit if time_limit is not None else conf["time_limit"]
        m.Params.MIPGap = mip_gap if mip_gap is not None else conf["mip_gap"]
        m.Params.OutputFlag = conf.get("output_flag", 0)
        m.optimize()

        st, temps = m.Status, m.Runtime
        gap = m.MIPGap if m.IsMIP and m.SolCount > 0 else None
        if st == GRB.OPTIMAL:
            r = Resultat(self.nom, OPTIMAL, m.ObjVal, gap, temps)
        elif st == GRB.TIME_LIMIT and m.SolCount > 0:
            r = Resultat(self.nom, LIMITE_AVEC_SOLUTION, m.ObjVal, gap, temps,
                         f"Limite de temps atteinte, meilleure solution gardée (gap {gap:.2%})."
                         if gap is not None else "Limite de temps atteinte, meilleure solution gardée.")
        elif st == GRB.TIME_LIMIT:
            r = Resultat(self.nom, LIMITE_SANS_SOLUTION, temps_s=temps,
                         message="Aucune solution dans la limite de temps : augmenter la limite "
                                 "ou réduire la taille de l'instance.")
        elif st in (GRB.INFEASIBLE, GRB.INF_OR_UNBD):
            m.computeIIS()
            noms = [c.ConstrName for c in m.getConstrs() if c.IISConstr]
            noms += [c.QCName for c in m.getQConstrs() if c.IISQConstr]
            r = Resultat(self.nom, INFAISABLE, temps_s=temps, message=self.expliquer_iis(noms), iis=noms)
        else:
            r = Resultat(self.nom, ERREUR, temps_s=temps, message=f"Statut Gurobi inattendu : {st}")
        self.resultat = r
        return r

    def executer(self, time_limit: float | None = None, mip_gap: float | None = None) -> Resultat:
        """Cycle complet : charger, construire, résoudre, écrire, journaliser."""
        try:
            self.charger_entrees()
            self.construire()
            r = self.resoudre(time_limit, mip_gap)
            kpis = []
            if r.ok:
                self.ecrire_sorties()
                kpis = self.kpis()
        except Exception as e:  # erreur de données ou de code : on la journalise
            r = Resultat(self.nom, ERREUR, message=f"{type(e).__name__} : {e}")
            kpis = []
            self.resultat = r
        self.db.journaliser(self.scenario_id, self.nom, r.statut, r.objectif, r.gap,
                            r.temps_s, r.message, kpis)
        return r
