"""M6 · Énergie des sites avec batteries (PL) — responsable : Membre 6.

    I' sites ouverts, H créneaux de durée τ.
    Variables : g achat, c charge, d décharge, s stock, w non fourni (toutes >= 0).
    Objectif : min Σ prix_h g + M w
    Contraintes : bilan (duale λ), dynamique du stock, s <= Smax, réserve hors coupure,
    puissances batterie, pas d'achat pendant une coupure, journée cyclique.
    Entrées : out_m1, out_m2, demande, energie_sites, tarifs_energie, creneaux.  Sorties : out_m6.
"""
from __future__ import annotations

import gurobipy as gp
from gurobipy import GRB

from core.base_module import OptimModule


class M6Energie(OptimModule):
    nom = "M6"
    type_pl = "PL"
    titre = "Énergie des sites avec batteries"
    principal = False

    def charger_entrees(self) -> None:
        # ex. self.sites = self.db.lire("sites_candidats"); self.p = self.db.parametres()
        raise NotImplementedError("M6 : charger_entrees à écrire")

    def construire(self) -> None:
        self.model = gp.Model("M6_energie")
        raise NotImplementedError("M6 : construire à écrire")

    def ecrire_sorties(self) -> None:
        # self.db.ecrire_sortie("out_m6", df, self.scenario_id)
        raise NotImplementedError("M6 : ecrire_sorties à écrire")

    def kpis(self) -> list[dict]:
        return []
