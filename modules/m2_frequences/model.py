"""M2 · Fréquences avec coût fixe des canaux (PLM) — responsable : Membre 2.

    I' sites ouverts (M1), C canaux, E_h paires < d_h (interdit), E_s paires entre d_h et d_s (pénalisé).
    Variables : a(i,c) binaire, v(c) binaire, s(i,k,c) >= 0 continue.
    Objectif : min Σ f_c v_c + Σ g_ik s_ikc
    Contraintes : nb canaux = min(r_i, n_max), a<=v, co-canal et canal adjacent interdits sur E_h,
    conflit modéré s >= a_ic + a_kc - 1 sur E_s.
    Entrées : out_m1, demande, sites_candidats, canaux, parametres.  Sorties : out_m2.
"""
from __future__ import annotations

import gurobipy as gp
from gurobipy import GRB

from core.base_module import OptimModule


class M2Frequences(OptimModule):
    nom = "M2"
    type_pl = "PLM"
    titre = "Fréquences avec coût fixe des canaux"
    principal = True

    def charger_entrees(self) -> None:
        # ex. self.sites = self.db.lire("sites_candidats"); self.p = self.db.parametres()
        raise NotImplementedError("M2 : charger_entrees à écrire")

    def construire(self) -> None:
        self.model = gp.Model("M2_frequences")
        raise NotImplementedError("M2 : construire à écrire")

    def ecrire_sorties(self) -> None:
        # self.db.ecrire_sortie("out_m2", df, self.scenario_id)
        raise NotImplementedError("M2 : ecrire_sorties à écrire")

    def kpis(self) -> list[dict]:
        return []
