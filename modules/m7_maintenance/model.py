"""M7 · Tournée de maintenance (PLNE) — responsable : Membre 7.

Ensembles : V = {0} ∪ V' : dépôt 0 et sites à maintenir V' (les nb_sites_tournee sites les
plus prioritaires parmi les sites ouverts du scénario et les sites en panne) ; O ⊂ V' sites
obligatoires (en alarme ou en panne).

Paramètres : t_ij temps de trajet = distance de Haversine × facteur_detour / vitesse ;
s_i durée d'intervention ; Tmax durée de travail ; n = |V'| ; λ poids du trajet ;
p_i = p0_i + a1 · abonnés_i / 1000 + a2 · 1[site non protégeable, M4]
            + a3 · (énergie déchargée_i + énergie non fournie_i) / Smax_i   (stress batterie, M6).

Variables : x(i,j) ∈ {0,1} le technicien va de i à j ; y(i) ∈ {0,1} site visité ;
u(i) ∈ [1, n] rang de visite (MTZ), entier.

    max  Σ_{i∈V'} p_i y_i - λ Σ_{i≠j} t_ij x_ij
    s.c. Σ_{j≠i} x_ij = y_i ; Σ_{j≠i} x_ji = y_i     ∀i ∈ V      sortie[i], entree[i]
         y_i <= y_0 ∀i ∈ V' ; y_i = 1 ∀i ∈ O           depot[i], obligatoire[i]
         u_i - u_j + n x_ij <= n - 1                  ∀i≠j ∈ V'   mtz[i,j]
         Σ t_ij x_ij + Σ s_i y_i <= Tmax               duree

y_0 = 1 de la spécification devient y_i <= y_0 : la tournée vide reste possible quand aucun
site ne tient dans Tmax (le technicien ne sort pas), au lieu d'un modèle infaisable.

Si les sites obligatoires ne tiennent pas dans Tmax, l'obligation du moins prioritaire est
levée (il est reporté au lendemain) et le modèle est relancé, jusqu'à obtenir une tournée :
M7 ne bloque jamais la chaîne.

Entrées : out_m1 (sites ouverts, abonnés), out_m4 (sites non protégeables, facultatif ; lu dans
base_scenario_id si le scénario courant n'en a pas, cas des pannes D1-D3),
out_m6 (stress batterie, facultatif), maintenance_sites, sites_candidats, energie_sites,
parametres (dépôt, vitesse, facteur_detour, tmax_h, nb_sites_tournee, a1, a2, a3, lambda_trajet).
Sortie : out_m7 (ordre de visite, site, heure d'arrivée, priorité, reporté).

Paramètres surchargeables via `params` : toute clé de `parametres`, plus base_scenario_id
(réseau de référence d'un scénario de panne : ses sites fermés ici sont en panne),
sites_en_panne (liste explicite), heure_depart (8 par défaut).
"""
from __future__ import annotations

import gurobipy as gp
import pandas as pd
from gurobipy import GRB

from core.base_module import INFAISABLE, OptimModule, Resultat
from core.geo import matrice_distances

PARAMS_SPECIAUX = {"base_scenario_id", "sites_en_panne", "heure_depart"}
DEPOT = "Dépôt"


class M7Maintenance(OptimModule):
    nom = "M7"
    type_pl = "PLNE"
    titre = "Tournée de maintenance"
    principal = False

    # ------------------------------------------------------------------ entrées
    def charger_entrees(self) -> None:
        p = self.db.parametres()
        p.update({k: v for k, v in self.params.items() if k not in PARAMS_SPECIAUX})
        self.p = p
        self.heure_depart = float(self.params.get("heure_depart", 8.0))

        out1 = self.db.lire("out_m1", self.scenario_id)
        if out1.empty:
            raise ValueError(f"Aucun résultat M1 pour le scénario « {self.scenario_id} » : lancer M1 d'abord.")
        ouverts = set(out1[(out1.type == "site") & (out1.ouvert == 1)].site_id)
        abonnes = out1[out1.type == "site"].set_index("site_id").abonnes.fillna(0).to_dict()

        pannes = set(self.params.get("sites_en_panne", []))
        base = self.params.get("base_scenario_id")
        if base and base != self.scenario_id:
            ref = self.db.lire("out_m1", base)
            ouverts_ref = set(ref[(ref.type == "site") & (ref.ouvert == 1)].site_id)
            pannes |= ouverts_ref - ouverts
            # un site en panne ne sert plus personne : on garde ses abonnés de référence
            abonnes |= {i: v for i, v in ref[ref.type == "site"].set_index("site_id").abonnes.items() if i in pannes}
        self.pannes = sorted(pannes)

        maint = self.db.lire("maintenance_sites").set_index("site_id")
        candidats = sorted((ouverts | pannes) & set(maint.index))
        if not candidats:
            raise ValueError("Aucun site ouvert à maintenir (maintenance_sites ne décrit aucun site ouvert).")

        # sites non protégeables (M4) et stress batterie (M6) : facultatifs
        out4 = self.db.lire("out_m4", self.scenario_id)
        if out4.empty and base and base != self.scenario_id:
            # pannes D1-D3 : M4 ne tourne pas, le réseau gelé est celui du scénario de base
            out4 = self.db.lire("out_m4", base)
        coupures = out4[(out4.type == "coupure") & (out4.non_protege_mbps.fillna(0) > 1e-6)]
        self.source_m4 = not out4.empty
        self.non_protegeables = set(coupures.site_id.dropna())
        out6 = self.db.lire("out_m6", self.scenario_id)
        self.source_m6 = not out6.empty
        smax = self.db.lire("energie_sites").set_index("site_id").batt_max_kwh
        stress = ((out6.groupby("site_id").decharge_kwh.sum() + out6.groupby("site_id").non_fourni_kwh.sum())
                  / smax.reindex(out6.site_id.unique())) if self.source_m6 else pd.Series(dtype=float)

        a1, a2, a3 = float(p["a1_abonnes"]), float(p["a2_non_protegeable"]), float(p["a3_energie"])
        self.detail = pd.DataFrame({
            "priorite_base": maint.priorite_base.reindex(candidats).astype(float),
            "abonnes": pd.Series({i: float(abonnes.get(i, 0) or 0) for i in candidats}),
            "non_protegeable": pd.Series({i: int(i in self.non_protegeables) for i in candidats}),
            "stress_batterie": pd.Series({i: float(stress.get(i, 0.0)) for i in candidats}),
            "en_alarme": maint.en_alarme.reindex(candidats).astype(int),
            "en_panne": pd.Series({i: int(i in pannes) for i in candidats}),
            "duree_h": maint.duree_intervention_h.reindex(candidats).astype(float),
        })
        d = self.detail
        d["priorite"] = (d.priorite_base + a1 * d.abonnes / 1000 + a2 * d.non_protegeable
                         + a3 * d.stress_batterie)
        d["obligatoire"] = ((d.en_alarme == 1) | (d.en_panne == 1)).astype(int)

        # V' : obligatoires d'abord, puis les plus prioritaires, dans la limite de nb_sites_tournee
        nb = max(int(p["nb_sites_tournee"]), int(d.obligatoire.sum()))
        ordre = d.sort_values(["obligatoire", "priorite"], ascending=False)
        self.Vp = list(ordre.index[:nb])
        self.hors_tournee = list(ordre.index[nb:])
        self.V = [DEPOT] + self.Vp
        self.O = [i for i in self.Vp if d.obligatoire[i]]

        cand = self.db.lire("sites_candidats").set_index("site_id")
        lat = [float(p["depot_lat"])] + [float(cand.lat[i]) for i in self.Vp]
        lon = [float(p["depot_lon"])] + [float(cand.lon[i]) for i in self.Vp]
        self.coords = dict(zip(self.V, zip(lat, lon)))
        D = matrice_distances(lat, lon, lat, lon) * float(p["facteur_detour"])
        self.km = {(a, b): float(D[x, y]) for x, a in enumerate(self.V) for y, b in enumerate(self.V) if a != b}
        self.t = {k: v / float(p["vitesse_kmh"]) for k, v in self.km.items()}
        self.reportes_forces: list[str] = []

    # ------------------------------------------------------------------ modèle
    def construire(self) -> None:
        V, Vp, n = self.V, self.Vp, len(self.Vp)
        pr, s = self.detail.priorite, self.detail.duree_h
        m = gp.Model("M7_maintenance")
        self.model = m
        arcs = list(self.t)
        x = m.addVars(arcs, vtype=GRB.BINARY, name="x")
        y = m.addVars(V, vtype=GRB.BINARY, name="y")
        u = m.addVars(Vp, lb=1, ub=max(n, 1), vtype=GRB.INTEGER, name="u")
        self.x, self.y, self.u = x, y, u

        self.trajet = gp.quicksum(self.t[a] * x[a] for a in arcs)
        m.setObjective(gp.quicksum(pr[i] * y[i] for i in Vp) - float(self.p["lambda_trajet"]) * self.trajet,
                       GRB.MAXIMIZE)
        m.addConstrs((x.sum(i, "*") == y[i] for i in V), "sortie")
        m.addConstrs((x.sum("*", i) == y[i] for i in V), "entree")
        m.addConstrs((y[i] <= y[DEPOT] for i in Vp), "depot")
        self.oblig = {i: m.addConstr(y[i] == 1, f"obligatoire[{i}]") for i in self.O}
        m.addConstrs((u[i] - u[j] + n * x[i, j] <= n - 1 for i in Vp for j in Vp if i != j), "mtz")
        m.addConstr(self.trajet + gp.quicksum(s[i] * y[i] for i in Vp) <= float(self.p["tmax_h"]), "duree")

    def resoudre(self, time_limit=None, mip_gap=None) -> Resultat:
        """Résolution ; si les obligatoires ne tiennent pas, lève l'obligation du moins prioritaire
        (reporté au lendemain) et relance, jusqu'à obtenir une tournée."""
        r = super().resoudre(time_limit, mip_gap)
        while r.statut == INFAISABLE and self.oblig:
            moins = min(self.oblig, key=lambda i: self.detail.priorite[i])
            self.model.remove(self.oblig.pop(moins))
            self.reportes_forces.append(moins)
            self.model.reset()
            r = super().resoudre(time_limit, mip_gap)
        if r.ok and self.reportes_forces:
            r.message = (f"Tournée trop courte pour tous les sites obligatoires : "
                         f"{', '.join(self.reportes_forces)} reporté(s) au lendemain (les moins prioritaires).")
        elif r.statut == INFAISABLE:
            r.message = (f"M7 infaisable : même sans site obligatoire, la journée de {float(self.p['tmax_h']):g} h "
                         "ne permet aucune tournée. Vérifier tmax_h et la position du dépôt.")
        return r

    # ------------------------------------------------------------------ sorties
    def tournee(self) -> list[str]:
        """Sites dans l'ordre de visite (sans le dépôt)."""
        suite, courant = [], DEPOT
        if self.y[DEPOT].X < 0.5:  # tournée vide
            return suite
        while True:
            courant = next(j for j in self.V if j != courant and self.x[courant, j].X > 0.5)
            if courant == DEPOT:
                return suite
            suite.append(courant)

    def ecrire_sorties(self) -> None:
        lignes, heure, prec = [], self.heure_depart, DEPOT
        self.ordre = self.tournee()
        for k, i in enumerate(self.ordre, start=1):
            heure += self.t[prec, i]
            lignes.append({"ordre": k, "site_id": i, "heure_arrivee": round(heure, 4),
                           "priorite": round(float(self.detail.priorite[i]), 4), "reporte": 0})
            heure += float(self.detail.duree_h[i])
            prec = i
        self.heure_retour = heure + (self.t[prec, DEPOT] if self.ordre else 0.0)
        for i in self.detail.index:
            if i not in self.ordre:
                lignes.append({"ordre": None, "site_id": i, "heure_arrivee": None,
                               "priorite": round(float(self.detail.priorite[i]), 4), "reporte": 1})
        self.sol = pd.DataFrame(lignes)
        self.db.ecrire_sortie("out_m7", self.sol, self.scenario_id)

    def kpis(self) -> list[dict]:
        pr = self.detail.priorite
        visites = self.ordre
        boucle = [DEPOT] + visites + [DEPOT]
        km = sum(self.km[a, b] for a, b in zip(boucle, boucle[1:])) if visites else 0.0
        trajet = sum(self.t[a, b] for a, b in zip(boucle, boucle[1:])) if visites else 0.0
        minutes = int(round(self.heure_retour * 60))
        oblig_reportes = [i for i in self.detail.index[self.detail.obligatoire == 1] if i not in visites]
        k = [
            {"nom": "Priorité traitée", "valeur": round(float(100 * pr[visites].sum() / pr[self.Vp].sum()), 1),
             "unite": "% de V'"},
            {"nom": "Sites visités", "valeur": len(visites), "unite": f"/ {len(self.Vp)}"},
            {"nom": "Durée de la tournée", "valeur": round(float(self.heure_retour - self.heure_depart), 2),
             "unite": f"h / {float(self.p['tmax_h']):g}"},
            {"nom": "dont trajet", "valeur": round(float(trajet), 2), "unite": "h"},
            {"nom": "Distance parcourue", "valeur": round(float(km), 1), "unite": "km"},
            {"nom": "Sites reportés", "valeur": len(self.detail) - len(visites), "unite": f"/ {len(self.detail)}"},
            {"nom": "Obligatoires reportés", "valeur": len(oblig_reportes), "unite": f"/ {len(self.O)}"},
            {"nom": "Retour au dépôt", "valeur": f"{minutes // 60:02d}h{minutes % 60:02d}", "unite": ""},
        ]
        if not (self.source_m4 and self.source_m6):
            manque = [m for m, ok in (("M4", self.source_m4), ("M6", self.source_m6)) if not ok]
            k.append({"nom": "Priorités sans", "valeur": " et ".join(manque), "unite": "(terme nul)"})
        return k
