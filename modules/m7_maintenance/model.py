"""M7 · Tournée de maintenance (PLNE) — responsable : Membre 7.

    V = {0} ∪ V' (dépôt + 10 à 12 sites prioritaires), O sites obligatoires.
    Variables : x(i,j), y(i) binaires, u(i) entier (MTZ).
    Objectif : max Σ p_i y_i - λ Σ t_ij x_ij
    Contraintes : degrés = y, dépôt et sites obligatoires, MTZ, durée <= Tmax.
    Si les obligatoires ne tiennent pas : retirer l'obligation des moins prioritaires (reportés).
    Entrées : out_m1, out_m4, out_m6, maintenance_sites, sites_candidats, parametres.  Sorties : out_m7.
"""
from __future__ import annotations

import gurobipy as gp
from gurobipy import GRB

from core.base_module import OptimModule


class M7Maintenance(OptimModule):
    nom = "M7"
    type_pl = "PLNE"
    titre = "Tournée de maintenance"
    principal = False

    def charger_entrees(self) -> None:
        # ex. self.sites = self.db.lire("sites_candidats"); self.p = self.db.parametres()
        raise NotImplementedError("M7 : charger_entrees à écrire")

    def construire(self) -> None:
        self.model = gp.Model("M7_maintenance")
        raise NotImplementedError("M7 : construire à écrire")

    def ecrire_sorties(self) -> None:
        # self.db.ecrire_sortie("out_m7", df, self.scenario_id)
        raise NotImplementedError("M7 : ecrire_sorties à écrire")

    def kpis(self) -> list[dict]:
        return []
