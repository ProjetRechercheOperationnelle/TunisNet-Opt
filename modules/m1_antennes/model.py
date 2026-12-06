"""M1 · Antennes et affectation des abonnés (PLNE) — responsable : Membre 1.

    I sites candidats, J zones, A couples (i,j) à portée, S zones sensibles, E existants, F en panne.
    Variables : x(i) site ouvert, z(i,j) affectation, u(j) zone non servie (toutes binaires).
    Objectif : min M*Σ w_j u_j + ε1*Σ d_ij w_j z_ij + ε2*Σ c_i x_i
    Contraintes : affectation, z<=x, capacité abonnés, charge radio, double couverture des
    zones sensibles, budget, nombre de sites, existants/pannes.
    Mode exploitation (params['mode']=='exploitation') : x fixés au réseau construit.
    Entrées : sites_candidats, zones_demande, parametres.  Sorties : out_m1, demande.
"""
from __future__ import annotations

import gurobipy as gp
from gurobipy import GRB

from core.base_module import OptimModule


class M1Antennes(OptimModule):
    nom = "M1"
    type_pl = "PLNE"
    titre = "Antennes et affectation des abonnés"
    principal = True

    def charger_entrees(self) -> None:
        # ex. self.sites = self.db.lire("sites_candidats"); self.p = self.db.parametres()
        raise NotImplementedError("M1 : charger_entrees à écrire")

    def construire(self) -> None:
        self.model = gp.Model("M1_antennes")
        raise NotImplementedError("M1 : construire à écrire")

    def ecrire_sorties(self) -> None:
        # self.db.ecrire_sortie("out_m1", df, self.scenario_id)
        raise NotImplementedError("M1 : ecrire_sorties à écrire")

    def kpis(self) -> list[dict]:
        return []
