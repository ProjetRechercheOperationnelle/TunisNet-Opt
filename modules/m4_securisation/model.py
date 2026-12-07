"""M4 · Sécurisation contre la coupure d'un lien (PLM) — responsable : Membre 4.

On part du réseau de M3 à sa dernière phase T et on le renforce pour qu'il survive à la
coupure de n'importe lequel de ses liens : on ajoute des liens de secours et de la capacité,
au moindre coût, en payant une pénalité pour le trafic qui reste coupé.

Ensembles : N nœuds (sites ouverts par M1 + nœuds du backbone, comme M3) ; N_c nœuds cœur
reliés au puits ω ; I' sites ouverts ; L0 liens actifs de M3 en phase T ; L1 liens candidats
non construits dont les deux extrémités sont dans N ; A arcs de L0 ∪ L1 dans les deux sens ;
Φ = L0 coupures étudiées (une seule fibre coupée à la fois).

Paramètres : x_l capacité installée par M3 (0 pour l ∈ L1) ; F_l coût fixe, k_l coût par Gbps,
U_l capacité maximale ; G_n capacité de sortie du cœur ; dem_i = demande_i (Mbps / 1000) ×
croissance_T ; p_i part protégée (part_protegee_sensible si le site sert une zone sensible,
sinon part_protegee_defaut) ; M pénalité par Gbps non protégé et par coupure.

Variables : b(l) ∈ {0,1} lien de secours construit (l ∈ L1) ; e(l) >= 0 capacité ajoutée
(l ∈ L0 ∪ L1) ; g(a,φ) >= 0 flux de secours sur l'arc a quand φ est coupé ; s(n,φ) >= 0 sortie
du cœur n vers ω ; m(i,φ) >= 0 trafic protégé du site i qui ne passe plus (non protégé).

    min  Σ_{l∈L1} F_l b_l + Σ_l k_l e_l + M Σ_φ Σ_i m_iφ
    s.c. Σ_{a∈δ+(n)} g_aφ - Σ_{a∈δ-(n)} g_aφ + s_nφ = p_n dem_n - m_nφ   ∀n,φ   conservation[n,φ]
         (s_nφ seulement si n ∈ N_c, p_n dem_n - m_nφ = 0 hors des sites)
         s_nφ <= G_n                                       ∀n∈N_c,φ        coeur[n,φ]
         g_uv,φ + g_vu,φ <= x_l + e_l                      ∀l≠φ,φ          capa[l,φ]
         g_aφ = 0 pour les deux arcs de φ                  (variables non créées)
         e_l <= U_l - x_l  (l ∈ L0) ;  e_l <= U_l b_l  (l ∈ L1)            plafond[l]
         0 <= m_iφ <= p_i dem_i
         m_iφ = 0      ∀i ∈ I_s, φ tels qu'un chemin i -> N_c existe sans φ   sensible[i,φ]

I_s : sites qui servent une zone sensible (out_m1). Leur protection est obligatoire dès
qu'un chemin de secours existe dans L0 ∪ L1 privé de φ (test de connexité) ; sinon m_iφ
reste libre et le site est signalé « sans secours possible ». Pour les autres sites, la
protection est un arbitrage économique : secours payé F + k e, ou pénalité M par Gbps.

En mode dégradé, la marge θ de M3 est consommée : un lien peut servir à 100 % de x_l + e_l.
Sans sites sensibles, le modèle est toujours réalisable grâce à m ; avec eux, il ne peut
l'être que par manque de capacité (U, G), et expliquer_iis le dit. Un site i est « non
protégeable » pour la coupure φ quand m_iφ > 0 dans la solution. M7 lit ces lignes.

Entrées : out_m3 (réseau de la dernière phase), demande et out_m1 (zones servies, pour les
sites sensibles), zones_demande, noeuds_backbone, liens_candidats, periodes, parametres
(part_protegee_sensible, part_protegee_defaut, penalite_non_protege).
Sortie : out_m4, deux types de lignes :
- 'lien' : un par lien de L0 ∪ L1 (secours_construit = b_l, NULL pour L0 ; capa_ajoutee_gbps = e_l) ;
- 'coupure' : un par coupure φ et par site i (coupure_link_id, site_id, non_protege_mbps = 1000 m_iφ).

Paramètres surchargeables via `params` : toute clé de `parametres`, plus coupures (liste de
link_id de L0 à étudier, toutes par défaut).
"""
from __future__ import annotations

import gurobipy as gp
import pandas as pd
from gurobipy import GRB

from core.base_module import OptimModule

PARAMS_SPECIAUX = {"coupures"}
EPS = 1e-6


class M4Securisation(OptimModule):
    nom = "M4"
    type_pl = "PLM"
    titre = "Sécurisation contre la coupure d'un lien"
    principal = False

    # ------------------------------------------------------------------ entrées
    def charger_entrees(self) -> None:
        p = self.db.parametres()
        p.update({k: v for k, v in self.params.items() if k not in PARAMS_SPECIAUX})
        self.p = p
        self.M = float(p["penalite_non_protege"])

        out3 = self.db.lire("out_m3", self.scenario_id)
        if out3.empty:
            raise ValueError(f"Aucun résultat M3 pour le scénario « {self.scenario_id} » : lancer M3 d'abord.")
        dem = self.db.lire("demande", self.scenario_id)
        if dem.empty:
            raise ValueError(f"Aucune demande pour le scénario « {self.scenario_id} » : lancer M1 d'abord.")

        per = self.db.lire("periodes").sort_values("t")
        self.t_final = int(out3.t.max())
        croissance = float(per.set_index("t").croissance.get(self.t_final, 1.0))

        self.sites = sorted(dem.site_id)
        dem_gbps = dem.set_index("site_id").demande_mbps / 1000 * croissance
        noeuds = self.db.lire("noeuds_backbone").set_index("node_id")
        self.Nc = list(noeuds.index[noeuds.type == "coeur"])
        self.N = self.sites + list(noeuds.index)
        self.G = noeuds.capa_sortie_gbps.reindex(self.Nc).astype(float).to_dict()

        # part protégée : 100 % pour un site qui sert une zone sensible
        zones = self.db.lire("zones_demande").set_index("zone_id")
        out1 = self.db.lire("out_m1", self.scenario_id)
        servies = out1[(out1.type == "zone") & out1.site_id.notna()]
        self.sensibles = set(servies[servies.zone_id.map(zones.sensible).fillna(0) == 1].site_id)
        ps, pd_ = float(p["part_protegee_sensible"]), float(p["part_protegee_defaut"])
        self.part = {i: ps if i in self.sensibles else pd_ for i in self.sites}
        self.dem = {i: float(dem_gbps[i]) for i in self.sites}
        self.prot = {i: self.part[i] * self.dem[i] for i in self.sites}

        # réseau : L0 actifs en phase T, L1 candidats restants dans N
        der = out3[out3.t == self.t_final].set_index("link_id")
        liens = self.db.lire("liens_candidats").set_index("link_id")
        liens = liens[liens.u.isin(self.N) & liens.v.isin(self.N)]
        self.liens = liens
        self.L0 = [l for l in liens.index if l in der.index and der.actif[l] == 1]
        self.L1 = [l for l in liens.index if l not in self.L0]
        self.L = self.L0 + self.L1
        self.x = {l: float(der.capacite_gbps[l]) if l in self.L0 else 0.0 for l in self.L}
        self.flux_m3 = {l: float(der.flux_gbps[l] or 0.0) for l in self.L0}
        if not self.L0:
            raise ValueError("M3 n'a activé aucun lien en dernière phase : rien à sécuriser.")

        demandees = self.params.get("coupures")
        self.Phi = [l for l in self.L0 if demandees is None or l in demandees]
        self.arcs = [(l, liens.u[l], liens.v[l]) for l in self.L] + [(l, liens.v[l], liens.u[l]) for l in self.L]

        # sites sensibles : protection obligatoire s'il reste un chemin vers le cœur sans φ
        self.obligatoires = {(i, phi) for phi in self.Phi for i in self.atteignables(phi) if i in self.sensibles}
        self.sans_secours = {(i, phi) for i in self.sensibles for phi in self.Phi
                             if (i, phi) not in self.obligatoires}

    def atteignables(self, coupe: str) -> set[str]:
        """Nœuds reliés au cœur dans L0 ∪ L1 privé du lien `coupe` (parcours en largeur)."""
        voisins: dict[str, list[str]] = {n: [] for n in self.N}
        for l in self.L:
            if l != coupe:
                u, v = self.liens.u[l], self.liens.v[l]
                voisins[u].append(v)
                voisins[v].append(u)
        vus, file = set(self.Nc), list(self.Nc)
        while file:
            for w in voisins[file.pop()]:
                if w not in vus:
                    vus.add(w)
                    file.append(w)
        return vus

    # ------------------------------------------------------------------ modèle
    def construire(self) -> None:
        L, L0, L1, Phi, N, Nc = self.L, self.L0, self.L1, self.Phi, self.N, self.Nc
        U, F, k = self.liens.capa_max_gbps.to_dict(), self.liens.cout_fixe.to_dict(), self.liens.cout_capa.to_dict()
        m = gp.Model("M4_securisation")
        self.model = m

        b = m.addVars(L1, vtype=GRB.BINARY, name="b")
        e = m.addVars(L, lb=0.0, name="e")
        g = m.addVars([(a, phi) for phi in Phi for a in self.arcs if a[0] != phi], lb=0.0, name="g")
        s = m.addVars(Nc, Phi, lb=0.0, name="s")
        mm = m.addVars(self.sites, Phi, lb=0.0, name="m")
        for i in self.sites:
            for phi in Phi:
                mm[i, phi].UB = self.prot[i]
        self.b, self.e, self.g, self.s, self.m = b, e, g, s, mm
        for i, phi in sorted(self.obligatoires):
            m.addConstr(mm[i, phi] == 0, f"sensible[{i},{phi}]")

        self.cout_liens = gp.quicksum(F[l] * b[l] for l in L1)
        self.cout_capa = gp.quicksum(k[l] * e[l] for l in L)
        self.penalite = self.M * mm.sum()
        m.setObjective(self.cout_liens + self.cout_capa + self.penalite, GRB.MINIMIZE)

        sortants = {n: [a for a in self.arcs if a[1] == n] for n in N}
        entrants = {n: [a for a in self.arcs if a[2] == n] for n in N}
        for phi in Phi:
            for n in N:
                rhs = self.prot[n] - mm[n, phi] if n in self.prot else 0.0
                m.addConstr(gp.quicksum(g[a, phi] for a in sortants[n] if a[0] != phi)
                            - gp.quicksum(g[a, phi] for a in entrants[n] if a[0] != phi)
                            + (s[n, phi] if n in Nc else 0) == rhs, f"conservation[{n},{phi}]")
            for n in Nc:
                m.addConstr(s[n, phi] <= self.G[n], f"coeur[{n},{phi}]")
            for l in L:
                if l == phi:
                    continue
                u, v = self.liens.u[l], self.liens.v[l]
                m.addConstr(g[(l, u, v), phi] + g[(l, v, u), phi] <= self.x[l] + e[l], f"capa[{l},{phi}]")
        for l in L0:
            m.addConstr(e[l] <= max(U[l] - self.x[l], 0.0), f"plafond[{l}]")
        for l in L1:
            m.addConstr(e[l] <= U[l] * b[l], f"plafond[{l}]")

    # ------------------------------------------------------------------ sorties
    def ecrire_sorties(self) -> None:
        liens = [{"type": "lien", "link_id": l,
                  "secours_construit": int(self.b[l].X > 0.5) if l in self.L1 else None,
                  "capa_ajoutee_gbps": round(self.e[l].X, 6)} for l in self.L]
        coupures = [{"type": "coupure", "coupure_link_id": phi, "site_id": i,
                     "non_protege_mbps": round(1000 * self.m[i, phi].X, 3)}
                    for phi in self.Phi for i in self.sites]
        self.sol = pd.DataFrame(liens + coupures)
        self.db.ecrire_sortie("out_m4", self.sol, self.scenario_id)

    def construits(self) -> list[str]:
        return [l for l in self.L1 if self.b[l].X > 0.5]

    def non_protege(self) -> pd.DataFrame:
        """Trafic non protégé (Gbps) par coupure et par site."""
        return pd.DataFrame({phi: {i: self.m[i, phi].X for i in self.sites} for phi in self.Phi})

    def avant_securisation(self) -> pd.DataFrame:
        """Même calcul sur le réseau de M3 seul (b = e = 0) : trafic coupé sans M4 (Gbps)."""
        assert self.model is not None
        lp = self.model.copy()
        lp.Params.OutputFlag = 0
        for v in lp.getVars():
            if v.VarName.startswith(("b[", "e[")):
                v.UB = 0.0
        for c in lp.getConstrs():  # sans secours, les sites sensibles ne peuvent pas être imposés
            if c.ConstrName.startswith("sensible["):
                lp.remove(c)
        lp.optimize()
        if lp.Status != GRB.OPTIMAL:
            return pd.DataFrame()
        return pd.DataFrame({phi: {i: lp.getVarByName(f"m[{i},{phi}]").X for i in self.sites}
                             for phi in self.Phi})

    def kpis(self) -> list[dict]:
        assert self.model is not None
        np_ = self.non_protege()
        avant = self.avant_securisation()
        total_prot = sum(self.prot.values()) * len(self.Phi)
        par_coupure = np_.sum()
        vuln = sorted({i for i in self.sites if (np_.loc[i] > EPS).any()})
        k = [
            {"nom": "Coût total (secours + pénalité)", "valeur": round(self.model.ObjVal), "unite": "DT"},
            {"nom": "dont liens de secours", "valeur": round(self.cout_liens.getValue()), "unite": "DT"},
            {"nom": "dont capacité ajoutée", "valeur": round(self.cout_capa.getValue()), "unite": "DT"},
            {"nom": "dont pénalité trafic non protégé", "valeur": round(self.penalite.getValue()), "unite": "DT"},
            {"nom": "Liens de secours construits", "valeur": len(self.construits()), "unite": f"/ {len(self.L1)}"},
            {"nom": "Capacité ajoutée", "valeur": round(sum(self.e[l].X for l in self.L), 2), "unite": "Gbps"},
            {"nom": "Coupures entièrement protégées", "valeur": int((par_coupure <= EPS).sum()),
             "unite": f"/ {len(self.Phi)}"},
            {"nom": "Sites non protégeables", "valeur": len(vuln), "unite": f"/ {len(self.sites)}"},
            {"nom": "Sites sensibles protégés", "valeur": len([i for i in self.sensibles if i not in vuln]),
             "unite": f"/ {len(self.sensibles)}"},
            {"nom": "Trafic protégé acheminé (toutes coupures)",
             "valeur": round(100 * (1 - np_.values.sum() / total_prot), 1) if total_prot else 100.0, "unite": "%"},
            {"nom": "Pire coupure : trafic non protégé", "valeur": round(1000 * float(par_coupure.max()), 1),
             "unite": "Mbps"},
        ]
        if not avant.empty:
            k += [
                {"nom": "Sans M4 : coupures entièrement protégées", "valeur": int((avant.sum() <= EPS).sum()),
                 "unite": f"/ {len(self.Phi)}"},
                {"nom": "Sans M4 : trafic protégé acheminé",
                 "valeur": round(100 * (1 - avant.values.sum() / total_prot), 1) if total_prot else 100.0,
                 "unite": "%"},
                {"nom": "Sans M4 : pire coupure", "valeur": round(1000 * float(avant.sum().max()), 1),
                 "unite": "Mbps"},
            ]
        return k

    # ------------------------------------------------------------------ infaisabilité
    def expliquer_iis(self, contraintes: list[str]) -> str:
        sens = sorted({c[len("sensible["):-1].split(",")[0] for c in contraintes if c.startswith("sensible[")})
        coupures = sorted({c[:-1].split(",")[-1] for c in contraintes if c.startswith(("sensible[", "coeur["))})
        if sens:
            cause = ("la sortie du cœur (capa_sortie_gbps)" if any(c.startswith("coeur[") for c in contraintes)
                     else "la capacité maximale des liens (capa_max_gbps)")
            return (f"M4 infaisable : impossible de protéger à 100 % le trafic des sites sensibles "
                    f"{', '.join(sens)} pendant la coupure de {', '.join(coupures) or '?'}, faute de "
                    f"capacité : {cause} est insuffisante. Augmenter cette capacité ou réduire "
                    "part_protegee_sensible.")
        return super().expliquer_iis(contraintes)
