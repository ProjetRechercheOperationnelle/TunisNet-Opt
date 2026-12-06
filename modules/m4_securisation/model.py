"""M4 · Sécurisation contre la coupure d'un lien (PLM) — responsable : Membre 4.

    L0 liens actifs (M3), L1 candidats non construits, Φ = L0 coupures.
    Variables : b(l) binaire, e(l) >= 0, g(a,φ) >= 0, m(i,φ) >= 0 (trafic non protégé).
    Objectif : min Σ F b + Σ k e + M Σ m
    Contraintes : conservation du trafic protégé par coupure, capacité en mode dégradé,
    plafonds U, e <= U b.  Toujours réalisable grâce à m.
    Entrées : out_m3, out_m1, demande, zones_demande, liens_candidats, parametres.  Sorties : out_m4.
"""
from __future__ import annotations

import gurobipy as gp
from gurobipy import GRB

from core.base_module import OptimModule


class M4Securisation(OptimModule):
    nom = "M4"
    type_pl = "PLM"
    titre = "Sécurisation contre la coupure d'un lien"
    principal = False

    def charger_entrees(self) -> None:
        # ex. self.sites = self.db.lire("sites_candidats"); self.p = self.db.parametres()
        raise NotImplementedError("M4 : charger_entrees à écrire")

    def construire(self) -> None:
        self.model = gp.Model("M4_securisation")
        raise NotImplementedError("M4 : construire à écrire")

    def ecrire_sorties(self) -> None:
        # self.db.ecrire_sortie("out_m4", df, self.scenario_id)
        raise NotImplementedError("M4 : ecrire_sorties à écrire")

    def kpis(self) -> list[dict]:
        return []
