"""M3 · Backbone fibre multi-période (PLM) — responsable : Membre 3.

    N nœuds (sites ouverts, agrégation, cœur), puits ω, L liens candidats, T={1,2} phases.
    Variables : y(l,t), o(n,t) binaires ; x(l,t) capacité, f(a,t) flux continus.
    Objectif : min Σ β_t [F (y_t - y_t-1) + k (x_t - x_t-1) + e f]
    Contraintes : conservation, capacité cœur, marge θ, x <= U y, irréversibilité,
    2 liens par nœud d'agrégation utilisé.
    Entrées : out_m1, demande, noeuds_backbone, liens_candidats, periodes, parametres.  Sorties : out_m3.
"""
from __future__ import annotations

import gurobipy as gp
from gurobipy import GRB

from core.base_module import OptimModule


class M3Backbone(OptimModule):
    nom = "M3"
    type_pl = "PLM"
    titre = "Backbone fibre multi-période"
    principal = True

    def charger_entrees(self) -> None:
        # ex. self.sites = self.db.lire("sites_candidats"); self.p = self.db.parametres()
        raise NotImplementedError("M3 : charger_entrees à écrire")

    def construire(self) -> None:
        self.model = gp.Model("M3_backbone")
        raise NotImplementedError("M3 : construire à écrire")

    def ecrire_sorties(self) -> None:
        # self.db.ecrire_sortie("out_m3", df, self.scenario_id)
        raise NotImplementedError("M3 : ecrire_sorties à écrire")

    def kpis(self) -> list[dict]:
        return []
