"""M3 · Backbone fibre multi-période (PLM) — responsable : Membre 3.

Ensembles : N nœuds = sites ouverts par M1 (table `demande` du scénario) + nœuds
d'agrégation + nœuds cœur (+ passerelles éventuelles, en transit) ; N_c nœuds cœur, reliés
à un puits fictif ω (Internet) ; N_a nœuds d'agrégation ; L liens candidats non orientés
dont les deux extrémités sont dans N ; A arcs dans les deux sens ; T phases (table `periodes`).

Paramètres : F_l coût fixe, k_l coût par Gbps installé (surchargeable par la rétroaction
de M5), U_l capacité maximale, e coût d'exploitation par Gbps acheminé et par phase,
β_t actualisation, dem_it = demande_i (Mbps / 1000) × croissance_t, G_n capacité de sortie
du cœur n, θ marge de sécurité.

Variables : y(l,t), o(n,t) ∈ {0,1} ; x(l,t) >= 0 capacité installée (Gbps) ;
f(a,t) >= 0 flux sur l'arc a ; g(n,t) >= 0 flux du cœur n vers ω. y(l,0) = x(l,0) = 0.

    min  Σ_t β_t [ Σ_l F_l (y_lt - y_l,t-1) + Σ_l k_l (x_lt - x_l,t-1) + Σ_a e f_at ]
    s.c. Σ_{a∈δ+(n)} f_at - Σ_{a∈δ-(n)} f_at + g_nt = dem_nt   ∀n,t    conservation[n,t]
         Σ_n g_nt = Σ_i dem_it                                ∀t      omega[t]
         g_nt <= G_n                                          ∀n∈N_c  coeur[n,t]
         f_uv,t + f_vu,t <= (1 - θ) x_lt                      ∀l,t    marge[l,t]
         x_lt <= U_l y_lt                                     ∀l,t    actif[l,t]
         y_lt >= y_l,t-1 ; x_lt >= x_l,t-1                    ∀l,t>1  irrev_y[l,t], irrev_x[l,t]
         y_lt <= o_nt                                         ∀n∈N_a, l∈δ(n), t   noeud_utilise[l,n,t]
         Σ_{l∈δ(n)} y_lt >= 2 o_nt                            ∀n∈N_a,t  deux_liens[n,t]

Entrées : demande (scénario courant, écrite par M1), noeuds_backbone, liens_candidats,
periodes, parametres (marge_theta, cout_exploitation_gbps).
Sortie : out_m3 (lien, phase, actif, capacité installée, flux total des deux sens),
lue par M4 (liens actifs) et M5 (réseau de la dernière phase).

Paramètres surchargeables via `params` : toute clé de `parametres`, plus
liens_interdits (liste de link_id retirés des candidats) et cout_capa (dict link_id -> k_l,
pour la rétroaction M5 -> M3).
"""
from __future__ import annotations
from abc import abstractmethod

import gurobipy as gp
import pandas as pd
from gurobipy import GRB

from core.base_module import OptimModule

PARAMS_SPECIAUX = {"liens_interdits", "cout_capa"}


class M3Backbone(OptimModule):
    nom = "M3"
    type_pl = "PLM"
    titre = "Backbone fibre multi-période"
    principal = True

    # ------------------------------------------------------------------ entrées
    def charger_entrees(self) -> None:
        p = self.db.parametres()
        p.update({k: v for k, v in self.params.items() if k not in PARAMS_SPECIAUX})
        self.p = p
        self.theta = float(p["marge_theta"])
        self.e = float(p["cout_exploitation_gbps"])

        dem = self.db.lire("demande", self.scenario_id)
        if dem.empty:
            raise ValueError(f"Aucune demande pour le scénario « {self.scenario_id} » : lancer M1 d'abord.")
        self.sites = sorted(dem.site_id)
        dem_gbps = dem.set_index("site_id").demande_mbps / 1000

        noeuds = self.db.lire("noeuds_backbone").set_index("node_id")
        self.noeuds = noeuds
        self.Nc = list(noeuds.index[noeuds.type == "coeur"])
        self.Na = list(noeuds.index[noeuds.type == "agregation"])
        self.N = self.sites + list(noeuds.index)
        if not self.Nc:
            raise ValueError("Aucun nœud cœur dans noeuds_backbone : le trafic ne peut pas sortir.")
        self.G = noeuds.capa_sortie_gbps.reindex(self.Nc).astype(float).to_dict()

        per = self.db.lire("periodes").sort_values("t")
        self.T = [int(t) for t in per.t]
        self.beta = dict(zip(self.T, per.actualisation.astype(float)))
        self.croissance = dict(zip(self.T, per.croissance.astype(float)))
        self.dem = {(n, t): float(dem_gbps.get(n, 0.0)) * self.croissance[t] for n in self.N for t in self.T}

        liens = self.db.lire("liens_candidats")
        interdits = set(self.params.get("liens_interdits", []))
        dans_n = liens.u.isin(self.N) & liens.v.isin(self.N) & ~liens.link_id.isin(interdits)
        self.liens = liens[dans_n].set_index("link_id")
        self.L = list(self.liens.index)
        self.k = self.liens.cout_capa.astype(float).to_dict() | {
            l: float(v) for l, v in self.params.get("cout_capa", {}).items() if l in self.liens.index}
        self.arcs = [(l, u, v) for l, (u, v) in zip(self.L, zip(self.liens.u, self.liens.v))]
        self.arcs += [(l, v, u) for l, u, v in list(self.arcs)]
        self.incidents = {n: [l for l in self.L if n in (self.liens.u[l], self.liens.v[l])] for n in self.N}

    # ------------------------------------------------------------------ modèle
    def construire(self) -> None:
        L, T, N, Nc, Na, arcs = self.L, self.T, self.N, self.Nc, self.Na, self.arcs
        U, F = self.liens.capa_max_gbps.to_dict(), self.liens.cout_fixe.to_dict()
        m = gp.Model("M3_backbone")
        self.model = m

        y = m.addVars(L, T, vtype=GRB.BINARY, name="y")
        o = m.addVars(Na, T, vtype=GRB.BINARY, name="o")
        x = m.addVars(L, T, lb=0.0, name="x")
        f = m.addVars([(a, t) for a in arcs for t in T], lb=0.0, name="f") # type: ignore
        g = m.addVars(Nc, T, lb=0.0, name="g")
        self.y, self.o, self.x, self.f, self.g = y, o, x, f, g

        def prec(var, l, t):  # valeur de la phase précédente, 0 avant la première
            i = T.index(t)
            return var[l, T[i - 1]] if i > 0 else 0

        self.cout_fixe = gp.quicksum(self.beta[t] * F[l] * (y[l, t] - prec(y, l, t)) for l in L for t in T)
        self.cout_capa = gp.quicksum(self.beta[t] * self.k[l] * (x[l, t] - prec(x, l, t)) for l in L for t in T)
        self.cout_expl = gp.quicksum(self.beta[t] * self.e * f[a, t] for a in arcs for t in T)
        m.setObjective(self.cout_fixe + self.cout_capa + self.cout_expl, GRB.MINIMIZE)

        sortants = {n: [a for a in arcs if a[1] == n] for n in N}
        entrants = {n: [a for a in arcs if a[2] == n] for n in N}
        for t in T:
            for n in N:
                m.addConstr(gp.quicksum(f[a, t] for a in sortants[n]) - gp.quicksum(f[a, t] for a in entrants[n])
                            + (g[n, t] if n in Nc else 0) == self.dem[n, t], f"conservation[{n},{t}]")
            m.addConstr(g.sum("*", t) == sum(self.dem[n, t] for n in N), f"omega[{t}]")
        m.addConstrs((g[n, t] <= self.G[n] for n in Nc for t in T), "coeur")
        for l, u, v in arcs[:len(L)]:
            for t in T:
                m.addConstr(f[(l, u, v), t] + f[(l, v, u), t] <= (1 - self.theta) * x[l, t], f"marge[{l},{t}]")
        m.addConstrs((x[l, t] <= U[l] * y[l, t] for l in L for t in T), "actif")
        m.addConstrs((y[l, t] >= y[l, T[i - 1]] for l in L for i, t in enumerate(T) if i > 0), "irrev_y")
        m.addConstrs((x[l, t] >= x[l, T[i - 1]] for l in L for i, t in enumerate(T) if i > 0), "irrev_x")
        m.addConstrs((y[l, t] <= o[n, t] for n in Na for l in self.incidents[n] for t in T), "noeud_utilise")
        m.addConstrs((gp.quicksum(y[l, t] for l in self.incidents[n]) >= 2 * o[n, t] for n in Na for t in T),
                     "deux_liens")

    # ------------------------------------------------------------------ sorties
    def flux_lien(self, l: str, t: int) -> float:
        u, v = self.liens.u[l], self.liens.v[l]
        return self.f[(l, u, v), t].X + self.f[(l, v, u), t].X

    def ecrire_sorties(self) -> None:
        lignes = [{"link_id": l, "t": t, "actif": int(self.y[l, t].X > 0.5),
                   "capacite_gbps": round(self.x[l, t].X, 6), "flux_gbps": round(self.flux_lien(l, t), 6)}
                  for l in self.L for t in self.T]
        self.sol = pd.DataFrame(lignes)
        self.db.ecrire_sortie("out_m3", self.sol, self.scenario_id)

    def relaxation(self) -> dict:
        """Relaxation continue (y, o dans [0, 1]) : borne inférieure du coût actualisé.
        En continu, on peut « ouvrir » une fraction de lien et ne payer qu'une fraction de F."""
        lp = self.model.relax() # type: ignore
        lp.Params.OutputFlag = 0
        lp.optimize()
        if lp.Status != GRB.OPTIMAL:
            return {}
        assert self.model is not None
        ecart = (self.model.ObjVal - lp.ObjVal) / abs(self.model.ObjVal) if self.model.ObjVal else 0.0
        return {"objectif_pl": lp.ObjVal, "ecart_integralite": 100 * ecart}

    @abstractmethod
    def kpis(self) -> list[dict]:
        s, tf = self.sol, self.T[-1]
        der = s[(s.t == tf) & (s.actif == 1)]
        km = float(self.liens.longueur_km.reindex(der.link_id).sum())
        util = (der.flux_gbps / der.capacite_gbps).where(der.capacite_gbps > 0)
        sortie = sum(self.g[n, tf].X for n in self.Nc) / max(sum(self.G.values()), 1e-9)
        agreg = sum(self.o[n, tf].X > 0.5 for n in self.Na)
        pl = self.relaxation()
        assert self.model is not None
        k = [
            {"nom": "Coût actualisé total", "valeur": round(self.model.ObjVal), "unite": "DT"},
            {"nom": "dont coûts fixes des liens", "valeur": round(self.cout_fixe.getValue()), "unite": "DT"},
            {"nom": "dont capacité installée", "valeur": round(self.cout_capa.getValue()), "unite": "DT"},
            {"nom": "dont exploitation", "valeur": round(self.cout_expl.getValue()), "unite": "DT"},
        ]
        for t in self.T:
            k.append({"nom": f"Liens actifs, phase {t}", "valeur": int(s[(s.t == t)].actif.sum()),
                      "unite": f"/ {len(self.L)}"})
        k += [
            {"nom": f"Fibre activée, phase {tf}", "valeur": round(km, 1), "unite": "km"},
            {"nom": f"Capacité installée, phase {tf}", "valeur": round(float(der.capacite_gbps.sum()), 1),
             "unite": "Gbps"},
            {"nom": f"Utilisation moyenne des liens, phase {tf}",
             "valeur": round(100 * float(util.mean()), 1) if util.notna().any() else 0.0, "unite": "%"},
            {"nom": f"Nœuds d'agrégation utilisés, phase {tf}", "valeur": agreg, "unite": f"/ {len(self.Na)}"},
            {"nom": f"Sortie du cœur utilisée, phase {tf}", "valeur": round(100 * sortie, 1), "unite": "%"},
            {"nom": f"Demande acheminée, phase {tf}",
             "valeur": round(sum(self.dem[n, tf] for n in self.N), 2), "unite": "Gbps"},
        ]
        if pl:
            k += [{"nom": "Borne PL (relaxation)", "valeur": round(pl["objectif_pl"]), "unite": "DT"},
                  {"nom": "Écart d'intégralité", "valeur": round(pl["ecart_integralite"], 1), "unite": "%"}]
        return k

    # ------------------------------------------------------------------ infaisabilité
    def expliquer_iis(self, contraintes: list[str]) -> str:
        def args(prefixe: str) -> list[list[str]]:
            return [c[len(prefixe) + 1:-1].split(",") for c in contraintes if c.startswith(prefixe + "[")]

        cons = args("conservation")
        if args("coeur") or args("omega"):
            phases = sorted({int(a[-1]) for a in args("coeur") + args("omega")}) or self.T
            t = phases[-1]
            total = sum(self.dem[n, t] for n in self.N)
            atteints = [n for n in self.Nc if self.incidents[n]]
            return (f"M3 infaisable : en phase {t}, la demande à acheminer ({total:.2f} Gbps) dépasse la capacité "
                    f"de sortie des nœuds cœur ({sum(self.G[n] for n in atteints):.2f} Gbps, "
                    f"{', '.join(atteints)}). Augmenter capa_sortie_gbps ou réduire la demande dans M1.")
        sites = sorted({a[0] for a in cons if a[0] in self.sites})
        if sites:
            isoles = [i for i in sites if not self.incidents[i]]
            if isoles:
                return (f"M3 infaisable : {', '.join(isoles)} n'a plus aucun lien candidat vers le backbone "
                        "(liens interdits ou absents de liens_candidats).")
            t = self.T[-1]
            detail = "; ".join(
                f"{i} : {self.dem[i, t]:.2f} Gbps en phase {t}, au plus "
                f"{(1 - self.theta) * sum(self.liens.capa_max_gbps[l] for l in self.incidents[i]):.2f} Gbps "
                f"sur ses liens ({', '.join(self.incidents[i])})" for i in sites)
            return (f"M3 infaisable : les liens candidats ne peuvent pas acheminer la demande de {detail}, "
                    f"marge θ = {self.theta:.0%} comprise. Ajouter un lien candidat, augmenter capa_max_gbps "
                    "ou réduire θ.")
        return super().expliquer_iis(contraintes)
