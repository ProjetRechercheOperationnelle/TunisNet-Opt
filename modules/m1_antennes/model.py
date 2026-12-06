"""M1 · Antennes et affectation des abonnés (PLNE) — responsable : Membre 1.

Ensembles : I sites candidats, J zones, A couples (i,j) avec d(i,j) <= portée(i),
N(j) sites qui atteignent j, S zones sensibles, E sites existants, F sites en panne.
Variables : x(i) site ouvert, z(i,j) zone j rattachée à i, u(j) zone non servie (binaires).

    min  M Σ w_j u_j + ε1 Σ d_ij w_j z_ij + ε2 Σ c_i x_i
    s.c. Σ_{i∈N(j)} z_ij + u_j = 1                 ∀j        affect[j]
         z_ij <= x_i                                ∀(i,j)    ouvert[i,j]
         Σ_j w_j z_ij <= K_i x_i                    ∀i        abonnes[i]
         Σ_j q_j z_ij <= ρ D_i x_i                  ∀i        radio[i]
         u_j = 0,  Σ_{i∈N(j)} x_i >= 2              ∀j∈S      sensible_servie[j], double_couverture[j]
         Σ c_i x_i <= B,  Σ x_i <= P                          budget, nb_sites_max
         x_i = 1 ∀i∈E,  x_i = 0 ∀i∈F                          existant[i], panne[i]

Mode exploitation (params["mode"] == "exploitation", scénarios de panne) : x est gelé
au réseau du scénario `base_scenario_id` moins les sites en panne ; seule l'affectation
est recalculée. Budget et double couverture ne s'appliquent plus ; une zone sensible non
servie est pénalisée 10 fois plus au lieu de rendre le modèle infaisable.

Paramètres surchargeables via `params` : toute clé de la table `parametres`, plus
mode, base_scenario_id, sites_en_panne (liste de site_id).
"""
from __future__ import annotations

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

from core.base_module import OptimModule
from core.config import settings
from core.geo import matrice_distances

PARAMS_SPECIAUX = {"mode", "base_scenario_id", "sites_en_panne"}


class M1Antennes(OptimModule):
    nom = "M1"
    type_pl = "PLNE"
    titre = "Antennes et affectation des abonnés"
    principal = True

    # ------------------------------------------------------------------ entrées
    def charger_entrees(self) -> None:
        self.sites = self.db.lire("sites_candidats").set_index("site_id")
        self.zones = self.db.lire("zones_demande").set_index("zone_id")
        p = self.db.parametres()
        p.update({k: v for k, v in self.params.items() if k not in PARAMS_SPECIAUX})
        self.p = p
        self.mode = self.params.get("mode", "planification")
        self.pannes = set(self.params.get("sites_en_panne", []))

        I, J = list(self.sites.index), list(self.zones.index)
        D = matrice_distances(self.zones.lat, self.zones.lon, self.sites.lat, self.sites.lon)
        self.dist = {(i, j): float(D[jj, ii]) for jj, j in enumerate(J) for ii, i in enumerate(I)}
        portee = self.sites.portee_km
        self.A = gp.tuplelist((i, j) for (i, j), d in self.dist.items() if d <= portee[i])
        self.I, self.J = I, J
        self.S = [j for j in J if self.zones.at[j, "sensible"] == 1]
        self.E = [i for i in I if self.sites.at[i, "existant"] == 1]
        self.w = self.zones.nb_users.astype(float).to_dict()
        self.q = (self.zones.nb_users * self.zones.debit_mbps_user).to_dict()

        self.reseau_gele: set[str] | None = None
        if self.mode == "exploitation":
            base = self.params.get("base_scenario_id", settings()["scenario_reference"])
            out = self.db.lire("out_m1", base)
            ouverts = out[(out.type == "site") & (out.ouvert == 1)].site_id
            if ouverts.empty:
                raise ValueError(f"Mode exploitation : aucun réseau construit pour le scénario « {base} ».")
            self.reseau_gele = set(ouverts)

    # ------------------------------------------------------------------ modèle
    def construire(self) -> None:
        I, J, A, S = self.I, self.J, self.A, self.S
        p, w, q, s = self.p, self.w, self.q, self.sites
        m = gp.Model("M1_antennes")
        self.model = m

        x = m.addVars(I, vtype=GRB.BINARY, name="x")
        z = m.addVars(A, vtype=GRB.BINARY, name="z")
        u = m.addVars(J, vtype=GRB.BINARY, name="u")
        self.x, self.z, self.u = x, z, u

        poids_u = {j: w[j] * (10 if (self.mode == "exploitation" and j in S) else 1) for j in J}
        m.setObjective(
            p["penalite_non_servi"] * gp.quicksum(poids_u[j] * u[j] for j in J)
            + p["eps_distance"] * gp.quicksum(self.dist[i, j] * w[j] * z[i, j] for i, j in A)
            + p["eps_cout"] * gp.quicksum(s.at[i, "cout_install"] * x[i] for i in I),
            GRB.MINIMIZE)

        m.addConstrs((z.sum("*", j) + u[j] == 1 for j in J), "affect")
        m.addConstrs((z[i, j] <= x[i] for i, j in A), "ouvert")
        m.addConstrs((gp.quicksum(w[j] * z[i, j] for _, j in A.select(i, "*"))
                      <= s.at[i, "capa_users"] * x[i] for i in I), "abonnes")
        m.addConstrs((gp.quicksum(q[j] * z[i, j] for _, j in A.select(i, "*"))
                      <= p["taux_charge_max"] * s.at[i, "capa_mbps"] * x[i] for i in I), "radio")

        if self.mode == "exploitation":
            for i in I:
                m.addConstr(x[i] == int(i in self.reseau_gele and i not in self.pannes), f"reseau_gele[{i}]")
            return

        for j in S:
            m.addConstr(u[j] == 0, f"sensible_servie[{j}]")
            m.addConstr(gp.quicksum(x[i] for i, _ in A.select("*", j)) >= 2, f"double_couverture[{j}]")
        m.addConstr(gp.quicksum(s.at[i, "cout_install"] * x[i] for i in I) <= p["budget_dt"], "budget")
        m.addConstr(x.sum() <= p["nb_sites_max"], "nb_sites_max")
        for i in self.E:
            if i not in self.pannes:
                m.addConstr(x[i] == 1, f"existant[{i}]")
        for i in self.pannes:
            m.addConstr(x[i] == 0, f"panne[{i}]")

    # ------------------------------------------------------------------ sorties
    def _solution(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        ouvert = {i: int(round(self.x[i].X)) for i in self.I}
        rattache = {j: i for (i, j) in self.A if self.z[i, j].X > 0.5}
        sites = pd.DataFrame({"site_id": self.I, "ouvert": [ouvert[i] for i in self.I]})
        sites["abonnes"] = [sum(self.w[j] for j, k in rattache.items() if k == i) for i in self.I]
        sites["demande_mbps"] = [sum(self.q[j] for j, k in rattache.items() if k == i) for i in self.I]
        sites["taux_charge"] = sites.demande_mbps / self.sites.capa_mbps.reindex(self.I).to_numpy()
        zones = pd.DataFrame({"zone_id": self.J, "site_id": [rattache.get(j) for j in self.J],
                              "abonnes": [self.w[j] for j in self.J],
                              "demande_mbps": [self.q[j] for j in self.J]})
        return sites, zones

    def ecrire_sorties(self) -> None:
        sites, zones = self._solution()
        self.sol_sites, self.sol_zones = sites, zones
        out = pd.concat([sites.assign(type="site"), zones.assign(type="zone")], ignore_index=True)
        self.db.ecrire_sortie("out_m1", out, self.scenario_id)
        ouverts = sites[sites.ouvert == 1]
        self.db.ecrire_sortie("demande", ouverts[["site_id", "demande_mbps"]].round(3), self.scenario_id)

    def relaxation(self) -> dict:
        """Relaxation continue (x, z, u dans [0, 1]) du modèle construit.

        Sa valeur est une borne inférieure de l'objectif du PLNE ; la couverture qu'elle
        donne est donc une borne supérieure de la couverture atteignable. L'écart
        d'intégralité mesure ce que coûte l'obligation de décisions entières
        (ouvrir un site entier, rattacher une zone entière à un seul site).
        """
        lp = self.model.relax()
        lp.Params.OutputFlag = 0
        lp.optimize()
        if lp.Status != GRB.OPTIMAL:
            return {}
        total = sum(self.w.values())
        non_servis = sum(self.w[j] * lp.getVarByName(self.u[j].VarName).X for j in self.J)
        ecart = (self.model.ObjVal - lp.ObjVal) / abs(self.model.ObjVal) if self.model.ObjVal else 0.0
        return {"objectif_pl": lp.ObjVal, "couverture_pl": 100 * (1 - non_servis / total),
                "ecart_integralite": 100 * ecart,
                "sites_fractionnaires": sum(0.01 < lp.getVarByName(self.x[i].VarName).X < 0.99 for i in self.I)}

    def kpis(self) -> list[dict]:
        sites, zones = self.sol_sites, self.sol_zones
        ouverts = sites[sites.ouvert == 1]
        total = zones.abonnes.sum()
        non_servis = zones.loc[zones.site_id.isna(), "abonnes"].sum()
        cout = float((self.sites.cout_install.reindex(ouverts.site_id)).sum())
        charge = ouverts.taux_charge * 100
        pl = self.relaxation()
        return [
            {"nom": "Taux de couverture", "valeur": round(100 * (1 - non_servis / total), 1), "unite": "%"},
            {"nom": "Abonnés non servis", "valeur": int(non_servis), "unite": "abonnés"},
            {"nom": "Coût total", "valeur": round(cout), "unite": "DT"},
            {"nom": "Sites ouverts", "valeur": int(len(ouverts)), "unite": f"/ {len(sites)}"},
            {"nom": "Charge moyenne", "valeur": round(float(charge.mean()), 1) if len(charge) else 0, "unite": "%"},
            {"nom": "Charge maximale", "valeur": round(float(charge.max()), 1) if len(charge) else 0, "unite": "%"},
        ] + ([
            {"nom": "Couverture borne PL", "valeur": round(pl["couverture_pl"], 1), "unite": "%"},
            {"nom": "Écart d'intégralité", "valeur": round(pl["ecart_integralite"], 1), "unite": "%"},
        ] if pl else [])

    # ------------------------------------------------------------------ infaisabilité
    def expliquer_iis(self, contraintes: list[str]) -> str:
        def ids(prefixe):
            return sorted(c[len(prefixe) + 1:-1] for c in contraintes if c.startswith(prefixe + "["))

        causes = []
        if "budget" in contraintes:
            causes.append(f"budget insuffisant ({self.p['budget_dt']:,.0f} DT)".replace(",", " "))
        if "nb_sites_max" in contraintes:
            causes.append(f"nombre maximal de sites trop faible ({int(self.p['nb_sites_max'])})")
        if ids("double_couverture"):
            causes.append("double couverture impossible pour les zones sensibles " + ", ".join(ids("double_couverture")))
        if ids("sensible_servie"):
            causes.append("zones sensibles impossibles à servir : " + ", ".join(ids("sensible_servie")))
        if ids("radio") or ids("abonnes"):
            causes.append("capacité insuffisante des stations " + ", ".join(sorted(set(ids("radio") + ids("abonnes")))))
        if ids("existant") or ids("panne"):
            causes.append("sites imposés (existants ou en panne) : " + ", ".join(ids("existant") + ids("panne")))
        if not causes:
            return super().expliquer_iis(contraintes)
        return "M1 infaisable : " + " ; ".join(causes) + "."
