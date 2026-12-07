"""M5 · Routage multiflot avec QoS et revenu (PL) — responsable : Membre 5.

Le trafic de chaque station est acheminé jusqu'à Internet (puits ω, derrière les nœuds cœur)
sur le réseau construit, créneau par créneau, en deux classes : critique (crit, latence
garantie) et best effort (be). Quand la capacité manque, une partie du trafic est écrêtée.

Ensembles : I' stations (table `demande` du scénario) ; N nœuds (stations + backbone) ;
N_c nœuds cœur ; L liens actifs de M3 en dernière phase + secours construits par M4, moins
les liens coupés (scénario D2) ; A arcs de L dans les deux sens ; Q = {crit, be} ; H créneaux.

Paramètres : d_iqh = demande_i × γ × part_q × φ_h (Mbps), avec γ la croissance de la phase
étudiée ; cap_l = 1000 (x_l + e_l) capacité de M3 + capacité ajoutée par M4 (Mbps) ;
Rad_i capacité radio de M2 (Mbps) ; G_n sortie du cœur ; lat_l latence (ms) ; Lmax latence
maximale du trafic critique ; ρ_q revenu par Mbps ; M pénalité par Mbps critique écrêté ;
κ poids de la latence (départage les chemins de même revenu).

Variables (toutes >= 0) : f(a,i,q,h) flux de la station i, classe q, sur l'arc a ;
s(n,i,q,h) sortie par le cœur n ; v(i,q,h) trafic écrêté.

    max  Σ_h Σ_i Σ_q ρ_q (d_iqh - v_iqh) - M Σ_h Σ_i v_i,crit,h - κ Σ lat_a f_aiqh
    s.c. Σ_{a∈δ+(n)} f_aiqh - Σ_{a∈δ-(n)} f_aiqh + s_niqh = (d_iqh - v_iqh) 1[n = i]
                                                         ∀n,i,q,h   conservation (s seulement si n ∈ N_c)
         Σ_i Σ_q (f_uv,iqh + f_vu,iqh) <= cap_l           ∀l,h       fibre[l,h]   (duale π_lh)
         Σ_q (d_iqh - v_iqh) <= Rad_i                     ∀i,h       radio[i,h]   (duale ν_ih)
         Σ_a lat_a f_a,i,crit,h <= Lmax (d_i,crit,h - v_i,crit,h)  ∀i,h  qos[i,h]   (duale μ_ih)
         Σ_i Σ_q s_niqh <= G_n                            ∀n∈N_c,h   coeur[n,h]
         v_iqh <= d_iqh

La contrainte qos borne la latence moyenne du trafic critique de chaque station (moyenne de
ses chemins, pondérée par le débit). Le modèle est toujours réalisable (v = d). C'est un PL :
π, ν, μ sont lues directement ; π donne la valeur d'un Mbps de fibre en plus, que la
rétroaction M5 -> M3 peut utiliser pour corriger le coût de capacité k_l.

Entrées : demande, out_m2 (capacité radio), out_m3 (réseau, dernière phase), out_m4 (secours,
facultatif), noeuds_backbone, liens_candidats, classes_trafic, creneaux, periodes, parametres
(penalite_critique, kappa_latence).
Sortie : out_m5, deux types de lignes :
- 'lien' : par lien et créneau : flux total, taux de charge, capacité résiduelle, π et sa plage ;
- 'site' : par station, classe et créneau : servi, écrêté, ν (radio), μ (qos, classe crit).

Paramètres surchargeables via `params` : toute clé de `parametres`, plus :
- base_scenario_id : scénario dont on lit out_m2, out_m3 et out_m4 si le scénario courant n'en
  a pas (scénarios de panne, réseau gelé) ;
- liens_coupes : liste de link_id retirés du réseau (D2) ;
- phase : phase de M3 dont on prend la croissance de la demande (défaut : la dernière) ;
- latence_max_ms : remplace Lmax de classes_trafic (étude de sensibilité).
"""
from __future__ import annotations

import gurobipy as gp
import pandas as pd
from gurobipy import GRB

from core.base_module import OptimModule
from core.duales import verifier_pl

PARAMS_SPECIAUX = {"base_scenario_id", "liens_coupes", "phase", "latence_max_ms"}
EPS = 1e-6


class M5Routage(OptimModule):
    nom = "M5"
    type_pl = "PL"
    titre = "Routage multiflot avec QoS et revenu"
    principal = True

    # ------------------------------------------------------------------ entrées
    def _lire(self, table: str):
        """Sortie amont du scénario courant, sinon du scénario de base (réseau gelé)."""
        df = self.db.lire(table, self.scenario_id)
        base = self.params.get("base_scenario_id")
        if df.empty and base and base != self.scenario_id:
            df = self.db.lire(table, base)
        return df

    def charger_entrees(self) -> None:
        p = self.db.parametres()
        p.update({k: v for k, v in self.params.items() if k not in PARAMS_SPECIAUX})
        self.p = p
        self.M = float(p["penalite_critique"])
        self.kappa = float(p["kappa_latence"])

        dem = self.db.lire("demande", self.scenario_id)
        if dem.empty:
            raise ValueError(f"Aucune demande pour le scénario « {self.scenario_id} » : lancer M1 d'abord.")
        out3 = self._lire("out_m3")
        if out3.empty:
            raise ValueError(f"Aucun réseau M3 pour le scénario « {self.scenario_id} » : lancer M3 d'abord.")
        out2 = self._lire("out_m2")
        if out2.empty:
            raise ValueError(f"Aucune capacité radio M2 pour le scénario « {self.scenario_id} » : "
                             "lancer M2 d'abord.")

        per = self.db.lire("periodes").set_index("t")
        self.phase = int(self.params.get("phase", out3.t.max()))
        self.gamma = float(per.croissance.get(self.phase, 1.0))

        cl = self.db.lire("classes_trafic").set_index("classe")
        self.Q = list(cl.index)
        self.rho = cl.revenu_mbps.astype(float).to_dict()
        self.Lmax = float(self.params.get("latence_max_ms", cl.latence_max_ms.get("crit")))
        cr = self.db.lire("creneaux").sort_values("h")
        self.H = [int(h) for h in cr.h]
        self.phi = dict(zip(self.H, cr.facteur_horaire.astype(float)))

        self.sites = sorted(dem.site_id)
        dem_i = dem.set_index("site_id").demande_mbps.astype(float)
        self.d = {(i, q, h): dem_i[i] * self.gamma * float(cl.part_trafic[q]) * self.phi[h]
                  for i in self.sites for q in self.Q for h in self.H}
        radio = out2[out2.type == "site"].set_index("site_id").capa_radio_mbps
        self.rad = {i: float(radio.get(i, 0.0) or 0.0) for i in self.sites}

        noeuds = self.db.lire("noeuds_backbone").set_index("node_id")
        self.Nc = list(noeuds.index[noeuds.type == "coeur"])
        self.N = self.sites + list(noeuds.index)
        self.G = {n: 1000 * float(noeuds.capa_sortie_gbps[n]) for n in self.Nc}

        # réseau : M3 (dernière phase) + secours M4, moins les liens coupés
        der = out3[(out3.t == out3.t.max()) & (out3.actif == 1)].set_index("link_id")
        cap = (1000 * der.capacite_gbps.astype(float)).to_dict()
        out4 = self._lire("out_m4")
        self.secours: list[str] = []
        if not out4.empty:
            l4 = out4[out4.type == "lien"].set_index("link_id")
            for l, r in l4.iterrows():
                if r.secours_construit == 1 or l in cap:
                    cap[l] = cap.get(l, 0.0) + 1000 * float(r.capa_ajoutee_gbps or 0.0)
                if r.secours_construit == 1:
                    self.secours.append(l)
        self.source_m4 = not out4.empty
        self.coupes = [l for l in self.params.get("liens_coupes", []) if l in cap]
        liens = self.db.lire("liens_candidats").set_index("link_id")
        garder = [l for l in cap if l not in self.coupes and liens.u[l] in self.N and liens.v[l] in self.N]
        self.liens = liens.loc[sorted(garder)]
        self.L = list(self.liens.index)
        self.cap = {l: cap[l] for l in self.L}
        self.lat = self.liens.latence_ms.astype(float).to_dict()
        self.arcs = [(l, self.liens.u[l], self.liens.v[l]) for l in self.L]
        self.arcs += [(l, v, u) for l, u, v in list(self.arcs)]

    # ------------------------------------------------------------------ modèle
    def construire(self) -> None:
        I, Q, H, N, Nc, arcs = self.sites, self.Q, self.H, self.N, self.Nc, self.arcs
        m = gp.Model("M5_routage")
        self.model = m
        cles = [(i, q, h) for i in I for q in Q for h in H]

        f = m.addVars([(a, i, q, h) for a in arcs for i, q, h in cles], lb=0.0, name="f")
        s = m.addVars([(n, i, q, h) for n in Nc for i, q, h in cles], lb=0.0, name="s")
        v = m.addVars(cles, lb=0.0, name="v")
        for k in cles:
            v[k].UB = self.d[k]
        self.f, self.s, self.v = f, s, v

        self.revenu = gp.quicksum(self.rho[q] * (self.d[i, q, h] - v[i, q, h]) for i, q, h in cles)
        self.penalite = self.M * gp.quicksum(v[i, "crit", h] for i in I for h in H)
        self.cout_latence = self.kappa * gp.quicksum(self.lat[a[0]] * f[a, i, q, h] for a in arcs
                                                     for i, q, h in cles)
        m.setObjective(self.revenu - self.penalite - self.cout_latence, GRB.MAXIMIZE)

        sortants = {n: [a for a in arcs if a[1] == n] for n in N}
        entrants = {n: [a for a in arcs if a[2] == n] for n in N}
        for i, q, h in cles:
            for n in N:
                m.addConstr(gp.quicksum(f[a, i, q, h] for a in sortants[n])
                            - gp.quicksum(f[a, i, q, h] for a in entrants[n])
                            + (s[n, i, q, h] if n in Nc else 0)
                            == ((self.d[i, q, h] - v[i, q, h]) if n == i else 0), f"conservation[{n},{i},{q},{h}]")
        U, W = self.liens.u.to_dict(), self.liens.v.to_dict()
        self.c_fibre = m.addConstrs(
            (gp.quicksum(f[(l, U[l], W[l]), i, q, h] + f[(l, W[l], U[l]), i, q, h] for i in I for q in Q)
             <= self.cap[l] for l in self.L for h in H), "fibre")
        self.c_radio = m.addConstrs(
            (gp.quicksum(self.d[i, q, h] - v[i, q, h] for q in Q) <= self.rad[i] for i in I for h in H), "radio")
        self.c_qos = m.addConstrs(
            (gp.quicksum(self.lat[a[0]] * f[a, i, "crit", h] for a in arcs)
             <= self.Lmax * (self.d[i, "crit", h] - v[i, "crit", h]) for i in I for h in H), "qos")
        self.c_coeur = m.addConstrs(
            (gp.quicksum(s[n, i, q, h] for i in I for q in Q) <= self.G[n] for n in Nc for h in H), "coeur")

    # ------------------------------------------------------------------ sorties
    def flux_lien(self, l: str, h: int) -> float:
        u, w = self.liens.u[l], self.liens.v[l]
        return sum(self.f[(l, u, w), i, q, h].X + self.f[(l, w, u), i, q, h].X for i in self.sites for q in self.Q)

    def latence(self, i: str, h: int) -> float | None:
        """Latence moyenne (ms) du trafic critique servi de la station i au créneau h."""
        servi = self.d[i, "crit", h] - self.v[i, "crit", h].X
        if servi <= EPS:
            return None
        return sum(self.lat[a[0]] * self.f[a, i, "crit", h].X for a in self.arcs) / servi

    def ecrire_sorties(self) -> None:
        assert self.model is not None
        verifier_pl(self.model)
        lignes = []
        for l in self.L:
            for h in self.H:
                c, flux = self.c_fibre[l, h], self.flux_lien(l, h)
                lignes.append({"type": "lien", "h": h, "link_id": l, "flux_mbps": round(flux, 3),
                               "taux_charge": round(flux / self.cap[l], 6) if self.cap[l] > 0 else None,
                               "capa_residuelle": round(self.cap[l] - flux, 3), "pi": c.Pi,
                               "sa_rhs_low": c.SARHSLow, "sa_rhs_up": c.SARHSUp})
        for i in self.sites:
            for h in self.H:
                r = self.c_radio[i, h]
                for q in self.Q:
                    ec = self.v[i, q, h].X
                    lignes.append({"type": "site", "h": h, "site_id": i, "classe": q,
                                   "servi_mbps": round(self.d[i, q, h] - ec, 3), "ecrete_mbps": round(ec, 3),
                                   "nu": r.Pi, "mu": self.c_qos[i, h].Pi if q == "crit" else None,
                                   "sa_rhs_low": r.SARHSLow, "sa_rhs_up": r.SARHSUp})
        self.sol = pd.DataFrame(lignes)
        self.db.ecrire_sortie("out_m5", self.sol, self.scenario_id)

    def kpis(self) -> list[dict]:
        assert self.model is not None
        I, H, Q = self.sites, self.H, self.Q
        dem = sum(self.d.values())
        ecr = {q: sum(self.v[i, q, h].X for i in I for h in H) for q in Q}
        dem_q = {q: sum(self.d[i, q, h] for i in I for h in H) for q in Q}
        charges = [self.flux_lien(l, h) / self.cap[l] for l in self.L for h in H if self.cap[l] > 0]
        lats = [x for i in I for h in H if (x := self.latence(i, h)) is not None]
        pis = [self.c_fibre[l, h].Pi for l in self.L for h in H]
        nus = [self.c_radio[i, h].Pi for i in I for h in H]
        mus = [self.c_qos[i, h].Pi for i in I for h in H]
        k = [
            {"nom": "Objectif (revenu − pénalité − latence)", "valeur": round(self.model.ObjVal, 1), "unite": "DT"},
            {"nom": "Revenu du trafic servi", "valeur": round(self.revenu.getValue(), 1), "unite": "DT"},
            {"nom": "Pénalité du critique écrêté", "valeur": round(self.penalite.getValue(), 1), "unite": "DT"},
            {"nom": "Demande servie", "valeur": round(100 * (1 - sum(ecr.values()) / dem), 2) if dem else 100.0,
             "unite": "%"},
            {"nom": "Trafic critique écrêté", "valeur": round(ecr.get("crit", 0.0), 1), "unite": "Mbps"},
            {"nom": "Trafic best effort écrêté", "valeur": round(ecr.get("be", 0.0), 1), "unite": "Mbps"},
            {"nom": "Charge maximale d'un lien", "valeur": round(100 * max(charges), 1) if charges else 0.0,
             "unite": "%"},
            {"nom": "Charge moyenne des liens", "valeur": round(100 * sum(charges) / len(charges), 1)
             if charges else 0.0, "unite": "%"},
            {"nom": "Latence moyenne du critique (pire station)", "valeur": round(max(lats), 3) if lats else 0.0,
             "unite": f"ms (max {self.Lmax})"},
            {"nom": "Liens saturés (π > 0)", "valeur": len({l for l in self.L for h in H
                                                           if abs(self.c_fibre[l, h].Pi) > EPS}),
             "unite": f"/ {len(self.L)}"},
            {"nom": "Stations limitées par la radio (ν > 0)",
             "valeur": len({i for i in I for h in H if abs(self.c_radio[i, h].Pi) > EPS}), "unite": f"/ {len(I)}"},
            {"nom": "Stations limitées par la latence (μ > 0)",
             "valeur": len({i for i in I for h in H if abs(self.c_qos[i, h].Pi) > EPS}), "unite": f"/ {len(I)}"},
            {"nom": "π max (valeur d'un Mbps de fibre)", "valeur": round(max(map(abs, pis)), 4) if pis else 0.0,
             "unite": "DT/Mbps"},
            {"nom": "ν max (valeur d'un Mbps radio)", "valeur": round(max(map(abs, nus)), 4) if nus else 0.0,
             "unite": "DT/Mbps"},
            {"nom": "μ max (valeur d'un ms de latence)", "valeur": round(max(map(abs, mus)), 4) if mus else 0.0,
             "unite": "DT/(Mbps·ms)"},
        ]
        if dem_q.get("crit"):
            k.insert(2, {"nom": "Critique servi", "valeur": round(100 * (1 - ecr["crit"] / dem_q["crit"]), 2),
                         "unite": "%"})
        return k
