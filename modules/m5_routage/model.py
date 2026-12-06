"""M5 · Routage multiflot avec QoS et revenu (PL) — responsable : Membre 5.

    N, A réseau M3 (phase 2) + secours M4, ω passerelle, Q={crit,be}, H créneaux.
    Variables : f(a,i,q,h) >= 0 flux, v(i,q,h) >= 0 trafic écrêté.
    Objectif : max Σ ρ_q (d - v) - M Σ v_crit - κ Σ lat f
    Contraintes : conservation, capacité fibre (duale π), capacité radio M2 (duale ν),
    QoS latence du critique (duale μ), 0 <= v <= d.
    Entrées : out_m2, out_m3, out_m4, demande, noeuds_backbone, liens_candidats, classes_trafic,
    creneaux.  Sorties : out_m5 (avec duales via core.duales).
"""
from __future__ import annotations

import gurobipy as gp
from gurobipy import GRB

from core.base_module import OptimModule


class M5Routage(OptimModule):
    nom = "M5"
    type_pl = "PL"
    titre = "Routage multiflot avec QoS et revenu"
    principal = True

    def charger_entrees(self) -> None:
        # ex. self.sites = self.db.lire("sites_candidats"); self.p = self.db.parametres()
        raise NotImplementedError("M5 : charger_entrees à écrire")

    def construire(self) -> None:
        self.model = gp.Model("M5_routage")
        raise NotImplementedError("M5 : construire à écrire")

    def ecrire_sorties(self) -> None:
        # self.db.ecrire_sortie("out_m5", df, self.scenario_id)
        raise NotImplementedError("M5 : ecrire_sorties à écrire")

    def kpis(self) -> list[dict]:
        return []
