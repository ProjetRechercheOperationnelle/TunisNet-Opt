"""M2 · Allocation des fréquences avec coût fixe des canaux (PLM) — responsable : Membre 2.

Ensembles : I' sites ouverts par M1 (table `demande` du scénario), C = {1..n} canaux
ordonnés par fréquence, E_h paires de sites à moins de d_h km (interférence forte,
interdite), E_s paires entre d_h et d_s km (interférence modérée, pénalisée). Le graphe
d'interférence est construit avec networkx.

Paramètres : b largeur de canal (MHz), η efficacité spectrale (bit/s/Hz) -> η·b Mbps par
canal ; r_i = ⌈demande_i / (η·b)⌉ canaux requis ; besoin_i = max(1, min(r_i, n_max)) ;
f_c coût d'activation (licence) ; g_ik = g·(1 - d_ik/d_s) poids d'un conflit modéré,
décroissant avec la distance.

Variables : a(i,c) ∈ {0,1} station i sur canal c ; v(c) ∈ {0,1} canal activé ;
s(i,k,c) >= 0 conflit modéré entre i et k sur c (continue -> PLM).

    min  Σ_c f_c v_c + Σ_{(i,k)∈E_s} Σ_c g_ik s_ikc
    s.c. Σ_c a_ic = besoin_i                              ∀i            nb_canaux[i]
         a_ic <= v_c                                       ∀i,c          active[i,c]
         a_ic + a_kc <= 1                                  ∀(i,k)∈E_h,c  cocanal[i,k,c]
         a_ic + a_k,c+1 <= 1 ; a_i,c+1 + a_kc <= 1         ∀(i,k)∈E_h,c<n adjacent[i,k,c], adjacent_inv[i,k,c]
         s_ikc >= a_ic + a_kc - 1                          ∀(i,k)∈E_s,c  conflit[i,k,c]

Pas de bris de symétrie : les canaux ne sont pas interchangeables (coûts différents,
contrainte de canal adjacent). Une station ouverte reçoit au moins un canal même si sa
demande est nulle (elle doit émettre pour couvrir sa zone).

Entrées : demande (scénario courant, écrite par M1), sites_candidats, canaux, parametres.
Sortie : out_m2 (type 'canal' : site, canal attribué ; type 'site' : nb_canaux, capa_radio_mbps),
lue par M5 (plafond radio) et M6 (consommation).

Paramètres surchargeables via `params` : toute clé de `parametres` (d_h_km, d_s_km,
n_max_canaux, poids_interference...), plus nb_canaux_dispo (n'utiliser que les k
premiers canaux, pour tester un spectre plus serré).
"""
from __future__ import annotations

import math

import gurobipy as gp
import networkx as nx
import pandas as pd
from gurobipy import GRB

from core.base_module import OptimModule
from core.geo import matrice_distances

PARAMS_SPECIAUX = {"nb_canaux_dispo"}


def graphe_interference(sites: pd.DataFrame, d_h: float, d_s: float) -> nx.Graph:
    """Graphe des sites (index site_id, colonnes lat, lon) : arête 'forte' si d < d_h,
    'moderee' si d_h <= d < d_s, avec la distance en attribut."""
    G = nx.Graph()
    ids = list(sites.index)
    G.add_nodes_from(ids)
    D = matrice_distances(sites.lat, sites.lon, sites.lat, sites.lon)
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            d = float(D[a, b])
            if d < d_h:
                G.add_edge(ids[a], ids[b], type="forte", distance=d)
            elif d < d_s:
                G.add_edge(ids[a], ids[b], type="moderee", distance=d)
    return G


class M2Frequences(OptimModule):
    nom = "M2"
    type_pl = "PLM"
    titre = "Fréquences avec coût fixe des canaux"
    principal = True

    # ------------------------------------------------------------------ entrées
    def charger_entrees(self) -> None:
        p = self.db.parametres()
        p.update({k: v for k, v in self.params.items() if k not in PARAMS_SPECIAUX})
        self.p = p
        dem = self.db.lire("demande", self.scenario_id)
        if dem.empty:
            raise ValueError(f"Aucune demande pour le scénario « {self.scenario_id} » : lancer M1 d'abord.")
        sites = self.db.lire("sites_candidats").set_index("site_id")
        self.sites = sites.loc[sorted(dem.site_id)]
        self.demande = dem.set_index("site_id").demande_mbps.to_dict()

        canaux = self.db.lire("canaux").sort_values("canal_id")
        k = self.params.get("nb_canaux_dispo")
        if k:
            canaux = canaux.head(int(k))
        self.C = [int(c) for c in canaux.canal_id]
        self.f = dict(zip(self.C, canaux.cout_activation.astype(float)))

        self.capa_canal = float(p["efficacite_spectrale"]) * float(p["largeur_canal_mhz"])
        n_max = int(p["n_max_canaux"])
        self.I = list(self.sites.index)
        self.requis = {i: math.ceil(round(self.demande[i] / self.capa_canal, 9)) for i in self.I}
        self.besoin = {i: max(1, min(self.requis[i], n_max)) for i in self.I}
        self.plafonnes = [i for i in self.I if self.requis[i] > n_max]

        d_h, d_s = float(p["d_h_km"]), float(p["d_s_km"])
        self.G = graphe_interference(self.sites, d_h, d_s)
        self.Eh = [(i, k) for i, k, t in self.G.edges(data="type") if t == "forte"]
        self.Es = [(i, k) for i, k, t in self.G.edges(data="type") if t == "moderee"]
        g = float(p["poids_interference"])
        self.g = {(i, k): g * (1 - self.G[i][k]["distance"] / d_s) for i, k in self.Es}

    # ------------------------------------------------------------------ modèle
    def construire(self) -> None:
        I, C, Eh, Es = self.I, self.C, self.Eh, self.Es
        m = gp.Model("M2_frequences")
        self.model = m

        a = m.addVars(I, C, vtype=GRB.BINARY, name="a")
        v = m.addVars(C, vtype=GRB.BINARY, name="v")
        s = m.addVars([(i, k, c) for i, k in Es for c in C], lb=0.0, name="s")
        self.a, self.v, self.s = a, v, s

        m.setObjective(gp.quicksum(self.f[c] * v[c] for c in C)
                       + gp.quicksum(self.g[i, k] * s[i, k, c] for i, k in Es for c in C), GRB.MINIMIZE)

        m.addConstrs((a.sum(i, "*") == self.besoin[i] for i in I), "nb_canaux")
        m.addConstrs((a[i, c] <= v[c] for i in I for c in C), "active")
        m.addConstrs((a[i, c] + a[k, c] <= 1 for i, k in Eh for c in C), "cocanal")
        suivants = list(zip(C[:-1], C[1:]))
        m.addConstrs((a[i, c] + a[k, c2] <= 1 for i, k in Eh for c, c2 in suivants), "adjacent")
        m.addConstrs((a[i, c2] + a[k, c] <= 1 for i, k in Eh for c, c2 in suivants), "adjacent_inv")
        m.addConstrs((s[i, k, c] >= a[i, c] + a[k, c] - 1 for i, k in Es for c in C), "conflit")

    # ------------------------------------------------------------------ sorties
    def ecrire_sorties(self) -> None:
        attrib = [(i, c) for i in self.I for c in self.C if self.a[i, c].X > 0.5]
        canaux = pd.DataFrame(attrib, columns=["site_id", "canal_id"]).assign(type="canal")
        nb = {i: sum(1 for k, _ in attrib if k == i) for i in self.I}
        sites = pd.DataFrame({"site_id": self.I, "nb_canaux": [nb[i] for i in self.I],
                              "capa_radio_mbps": [nb[i] * self.capa_canal for i in self.I]}).assign(type="site")
        self.sol_canaux, self.sol_sites = canaux, sites
        self.db.ecrire_sortie("out_m2", pd.concat([canaux, sites], ignore_index=True), self.scenario_id)

    def conflits(self) -> list[tuple[str, str, int]]:
        """Conflits modérés résiduels (i, k, canal) dans la solution."""
        return [(i, k, c) for i, k in self.Es for c in self.C
                if self.a[i, c].X > 0.5 and self.a[k, c].X > 0.5]

    def kpis(self) -> list[dict]:
        actives = [c for c in self.C if self.v[c].X > 0.5]
        conflits = self.conflits()
        penalite = sum(self.g[i, k] for i, k, _ in conflits)
        capa = self.sol_sites.set_index("site_id").capa_radio_mbps
        couverture = sum(min(capa[i], self.demande[i]) for i in self.I) / max(sum(self.demande.values()), 1e-9)
        return [
            {"nom": "Canaux activés", "valeur": len(actives), "unite": f"/ {len(self.C)}"},
            {"nom": "Coût des licences", "valeur": round(sum(self.f[c] for c in actives)), "unite": "DT"},
            {"nom": "Conflits modérés résiduels", "valeur": len(conflits), "unite": ""},
            {"nom": "Pénalité d'interférence", "valeur": round(penalite), "unite": "DT"},
            {"nom": "Capacité radio totale", "valeur": round(float(capa.sum())), "unite": "Mbps"},
            {"nom": "Demande couverte par la capacité radio", "valeur": round(100 * couverture, 1), "unite": "%"},
            {"nom": "Stations plafonnées à n_max", "valeur": len(self.plafonnes), "unite": f"/ {len(self.I)}"},
            {"nom": "Canaux par station (moyenne)", "valeur": round(len(self.sol_canaux) / max(len(self.I), 1), 2),
             "unite": ""},
        ]

    # ------------------------------------------------------------------ infaisabilité
    def expliquer_iis(self, contraintes: list[str]) -> str:
        sites = sorted({x for c in contraintes if c.startswith(("cocanal[", "adjacent[", "adjacent_inv["))
                        for x in c[c.index("[") + 1:-1].split(",")[:2]})
        nb = sorted(c[len("nb_canaux["):-1] for c in contraintes if c.startswith("nb_canaux["))
        trop = [i for i in nb if self.besoin.get(i, 0) > len(self.C)]
        if trop:
            return (f"M2 infaisable : {', '.join(f'{i} demande {self.besoin[i]} canaux' for i in trop)}, "
                    f"mais seulement {len(self.C)} canaux sont disponibles. "
                    "Ajouter des canaux ou réduire n_max_canaux.")
        if not sites and not nb:
            return super().expliquer_iis(contraintes)
        groupe = nb or sites
        besoin = ", ".join(f"{i} : {self.besoin[i]}" for i in groupe if i in self.besoin)
        return (f"M2 infaisable : {len(self.C)} canaux ne suffisent pas pour séparer les stations proches "
                f"(< {float(self.p['d_h_km']):g} km) {', '.join(sites or nb)} ; canaux requis ({besoin}), "
                "chaque paire de voisines exigeant des canaux différents et non adjacents. "
                "Ajouter des canaux, réduire d_h ou réduire la demande de ces stations dans M1.")
