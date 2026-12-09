"""M6 · Énergie des sites avec batteries (PL) — responsable : Membre 6.

Ensembles : I' sites ouverts (table `demande` du scénario, écrite par M1), H créneaux
d'une journée type de durée τ_h (table `creneaux`).

Paramètres : Cons_ih = τ_h (P0_i + p_c nb_canaux_i + p_t demande_i φ_h) consommation (kWh),
nb_canaux de M2 ; prix_h tarif (DT/kWh) ; dispo_ih ∈ {0,1} réseau électrique disponible
(tarifs_energie.dispo_reseau, et 0 pendant une coupure) ; Gmax puissance souscrite ;
Smax_i, R_i, S0_i capacité, réserve et charge initiale de la batterie ; Pc_i, Pd_i
puissances de charge et de décharge ; ηc, ηd rendements ; M pénalité par kWh non fourni.

Variables (toutes >= 0) : g achat, c charge, d décharge, s stock en fin de créneau,
w énergie non fournie.

    min  Σ_i Σ_h (prix_h g_ih + M w_ih)
    s.c. g_ih + d_ih - c_ih + w_ih = Cons_ih          ∀i,h  bilan[i,h]      (duale λ_ih)
         s_ih = s_i,h-1 + ηc c_ih - d_ih / ηd          ∀i,h  stock[i,h]      (s_i0 = S0_i)
         s_ih <= Smax_i                                ∀i,h  capa_batt[i,h]  (duale : valeur d'un kWh de batterie)
         s_ih >= R_i dispo_ih                          ∀i,h  reserve[i,h]    (réserve libérée pendant une coupure)
         c_ih <= τ_h Pc_i ; d_ih <= τ_h Pd_i           ∀i,h  charge_max, decharge_max
         g_ih <= τ_h Gmax dispo_ih                     ∀i,h  achat_max       (pas d'achat pendant une coupure)
         s_i,|H| >= S0_i                               ∀i hors coupure  cyclique[i]

La journée cyclique ne s'impose pas aux sites coupés : un jour de coupure, la batterie peut
finir plus bas qu'elle n'a commencé (elle se recharge le lendemain). Sinon, une coupure en
soirée ne laisserait utiliser que Smax - S0 de la batterie, réserve comprise.
Le modèle est toujours réalisable grâce à w. C'est un PL : les duales sont lues directement.

Entrées : demande, out_m1 (délégation des sites), out_m2 (nb_canaux), energie_sites,
tarifs_energie, creneaux, zones_demande, parametres.
Sortie : out_m6 (par site et créneau : achat, charge, décharge, stock, non fourni, λ, duale batterie).

Paramètres surchargeables via `params` : toute clé de `parametres` (gmax_kw, penalite_energie,
rendement_charge...), plus :
- base_scenario_id : scénario dont on lit out_m2 si le scénario courant n'en a pas (pannes) ;
- coupure_electrique : {"delegation": str ou liste, "duree_h": float, "creneaux": [h...] (facultatif)}.
  Sans "creneaux", la coupure couvre les créneaux consécutifs de plus forte consommation.
"""
from __future__ import annotations

import math

import gurobipy as gp
import pandas as pd
from gurobipy import GRB

from core.base_module import OptimModule
from core.config import settings
from core.duales import duales_contraintes, verifier_pl

PARAMS_SPECIAUX = {"base_scenario_id", "coupure_electrique"}


def delegation_des_sites(db, scenario_id: str, sites: list[str]) -> dict[str, str]:
    """Délégation d'un site : celle des abonnés qu'il sert (out_m1), sinon celle de la zone la plus proche."""
    zones = db.lire("zones_demande").set_index("zone_id")
    out = db.lire("out_m1", scenario_id)
    rattach = out[(out.type == "zone") & out.site_id.notna()].join(zones.delegation, on="zone_id")
    deleg = rattach.groupby(["site_id", "delegation"]).abonnes.sum().reset_index()
    res = deleg.sort_values("abonnes").groupby("site_id").delegation.last().to_dict()
    cand = db.lire("sites_candidats").set_index("site_id")
    for i in sites:
        if i not in res:
            d2 = (zones.lat - cand.lat[i]) ** 2 + (zones.lon - cand.lon[i]) ** 2
            res[i] = zones.delegation[d2.idxmin()]
    return {i: res[i] for i in sites}


class M6Energie(OptimModule):
    nom = "M6"
    type_pl = "PL"
    titre = "Énergie des sites avec batteries"
    principal = False

    # ------------------------------------------------------------------ entrées
    def charger_entrees(self) -> None:
        p = self.db.parametres()
        p.update({k: v for k, v in self.params.items() if k not in PARAMS_SPECIAUX})
        self.p = p

        dem = self.db.lire("demande", self.scenario_id)
        if dem.empty:
            raise ValueError(f"Aucune demande pour le scénario « {self.scenario_id} » : lancer M1 d'abord.")
        self.I = sorted(dem.site_id)
        demande = dem.set_index("site_id").demande_mbps

        m2 = self.db.lire("out_m2", self.scenario_id)
        source_m2 = self.scenario_id
        if m2.empty:
            source_m2 = self.params.get("base_scenario_id", settings()["scenario_reference"])
            m2 = self.db.lire("out_m2", source_m2)
        if m2.empty:
            raise ValueError(f"Aucun résultat M2 pour le scénario « {self.scenario_id} » : lancer M2 d'abord.")
        canaux = m2[m2.type == "site"].set_index("site_id").nb_canaux
        manquants = [i for i in self.I if i not in canaux.index]
        if manquants:
            raise ValueError(f"M2 (scénario « {source_m2} ») n'a pas de canaux pour {', '.join(manquants)} : "
                             "relancer M2.")
        self.nb_canaux = canaux.reindex(self.I).astype(int).to_dict()

        cr = self.db.lire("creneaux").sort_values("h")
        tarifs = self.db.lire("tarifs_energie").set_index("h")
        self.H = [int(h) for h in cr.h]
        self.tau = dict(zip(self.H, cr.duree_h.astype(float)))
        self.phi = dict(zip(self.H, cr.facteur_horaire.astype(float)))
        self.libelle = dict(zip(self.H, cr.libelle))
        self.prix = tarifs.prix_dt_kwh.reindex(self.H).astype(float).to_dict()
        reseau = tarifs.dispo_reseau.reindex(self.H).fillna(1).astype(int).to_dict()

        e = self.db.lire("energie_sites").set_index("site_id")
        absents = [i for i in self.I if i not in e.index]
        if absents:
            raise ValueError(f"energie_sites ne décrit pas les sites {', '.join(absents)}.")
        self.e = e.loc[self.I]
        self.cons = {(i, h): self.tau[h] * (self.e.p0_kw[i] + self.e.p_canal_kw[i] * self.nb_canaux[i]
                                            + self.e.p_trafic_kw[i] * demande[i] * self.phi[h])
                     for i in self.I for h in self.H}

        # coupure d'électricité (scénario D3)
        self.delegation = delegation_des_sites(self.db, self.scenario_id, self.I)
        self.coupure = dict(self.params.get("coupure_electrique") or {})
        self.sites_coupes: list[str] = []
        self.creneaux_coupes: list[int] = []
        if self.coupure.get("delegation"):
            delegs = self.coupure["delegation"]
            delegs = {delegs} if isinstance(delegs, str) else set(delegs)
            self.sites_coupes = [i for i in self.I if self.delegation[i] in delegs]
            self.creneaux_coupes = [int(h) for h in self.coupure.get("creneaux") or self._pire_fenetre()]
        self.dispo = {(i, h): int(reseau[h] and not (i in self.sites_coupes and h in self.creneaux_coupes))
                      for i in self.I for h in self.H}

    def _pire_fenetre(self) -> list[int]:
        """Créneaux consécutifs couvrant duree_h, là où la consommation totale est la plus forte."""
        duree = float(self.coupure.get("duree_h", 8))
        k = min(len(self.H), max(1, math.ceil(duree / self.tau[self.H[0]] - 1e-9)))
        conso = [sum(self.cons[i, h] for i in self.I) for h in self.H]
        debut = max(range(len(self.H) - k + 1), key=lambda a: sum(conso[a:a + k]))
        return self.H[debut:debut + k]

    # ------------------------------------------------------------------ modèle
    def construire(self) -> None:
        I, H, e = self.I, self.H, self.e
        etac, etad = float(self.p["rendement_charge"]), float(self.p["rendement_decharge"])
        gmax, M = float(self.p["gmax_kw"]), float(self.p["penalite_energie"])
        m = gp.Model("M6_energie")
        self.model = m

        g = m.addVars(I, H, lb=0.0, name="g")
        c = m.addVars(I, H, lb=0.0, name="c")
        d = m.addVars(I, H, lb=0.0, name="d")
        s = m.addVars(I, H, lb=0.0, name="s")
        w = m.addVars(I, H, lb=0.0, name="w")
        self.g, self.c, self.d, self.s, self.w = g, c, d, s, w

        m.setObjective(gp.quicksum(self.prix[h] * g[i, h] + M * w[i, h] for i in I for h in H), GRB.MINIMIZE)

        self.bilan = m.addConstrs((g[i, h] + d[i, h] - c[i, h] + w[i, h] == self.cons[i, h]
                                   for i in I for h in H), "bilan")
        for i in I:
            for k, h in enumerate(H):
                avant = s[i, H[k - 1]] if k > 0 else float(e.batt_init_kwh[i])
                m.addConstr(s[i, h] == avant + etac * c[i, h] - d[i, h] / etad, f"stock[{i},{h}]")
        self.capa_batt = m.addConstrs((s[i, h] <= float(e.batt_max_kwh[i]) for i in I for h in H), "capa_batt")
        m.addConstrs((s[i, h] >= float(e.reserve_kwh[i]) * self.dispo[i, h] for i in I for h in H), "reserve")
        m.addConstrs((c[i, h] <= self.tau[h] * float(e.p_charge_kw[i]) for i in I for h in H), "charge_max")
        m.addConstrs((d[i, h] <= self.tau[h] * float(e.p_decharge_kw[i]) for i in I for h in H), "decharge_max")
        m.addConstrs((g[i, h] <= self.tau[h] * gmax * self.dispo[i, h] for i in I for h in H), "achat_max")
        m.addConstrs((s[i, H[-1]] >= float(e.batt_init_kwh[i]) for i in I if i not in self.sites_coupes), "cyclique")

    # ------------------------------------------------------------------ sorties
    def ecrire_sorties(self) -> None:
        verifier_pl(self.model)
        lam = duales_contraintes(self.bilan, ["site_id", "h"], "lambda").set_index(["site_id", "h"])["lambda"]
        batt = duales_contraintes(self.capa_batt, ["site_id", "h"], "pi").set_index(["site_id", "h"])["pi"]
        lignes = [{"site_id": i, "h": h, "achat_kwh": self.g[i, h].X, "charge_kwh": self.c[i, h].X,
                   "decharge_kwh": self.d[i, h].X, "stock_kwh": self.s[i, h].X, "non_fourni_kwh": self.w[i, h].X,
                   "lambda": lam[i, h], "duale_batt": -batt[i, h]}  # valeur (>= 0) d'un kWh de batterie en plus
                  for i in self.I for h in self.H]
        self.sol = pd.DataFrame(lignes)
        self.db.ecrire_sortie("out_m6", self.sol, self.scenario_id)

    def autonomie_h(self) -> dict[str, float]:
        """Heures de fonctionnement sur batterie pleine, au pic de consommation (rendement de décharge compris)."""
        etad = float(self.p["rendement_decharge"])
        return {i: float(self.e.batt_max_kwh[i]) * etad / max(self.cons[i, h] / self.tau[h] for h in self.H)
                for i in self.I}

    def kpis(self) -> list[dict]:
        s = self.sol
        achats = {h: s[s.h == h].achat_kwh.sum() for h in self.H}
        cout = sum(self.prix[h] * achats[h] for h in self.H)
        creux = min(self.prix.values())
        part_creux = sum(a for h, a in achats.items() if self.prix[h] == creux) / max(sum(achats.values()), 1e-9)
        non_fourni = s.groupby("site_id").non_fourni_kwh.sum()
        insuffisants = non_fourni[non_fourni > 1e-6]
        conso = sum(self.cons.values())
        k = [
            {"nom": "Coût énergétique journalier", "valeur": round(float(cout), 1), "unite": "DT"},
            {"nom": "Consommation journalière", "valeur": round(float(conso), 1), "unite": "kWh"},
            {"nom": "Achats en heures creuses", "valeur": round(float(100 * part_creux), 1), "unite": "%"},
            {"nom": "Énergie fournie par les batteries", "valeur": round(float(s.decharge_kwh.sum()), 1),
             "unite": "kWh"},
            {"nom": "Énergie non fournie", "valeur": round(float(s.non_fourni_kwh.sum()), 1), "unite": "kWh"},
            {"nom": "Sites à autonomie insuffisante", "valeur": len(insuffisants), "unite": f"/ {len(self.I)}"},
            {"nom": "Autonomie minimale au pic", "valeur": round(float(min(self.autonomie_h().values())), 1), "unite": "h"},
            {"nom": "Coût marginal λ maximal", "valeur": round(float(s["lambda"].max()), 2), "unite": "DT/kWh"},
            {"nom": "Valeur max d'un kWh de batterie", "valeur": round(float(s.duale_batt.max()), 2),
             "unite": "DT/kWh"},
        ]
        if self.sites_coupes:
            k.append({"nom": "Sites touchés par la coupure", "valeur": len(self.sites_coupes),
                      "unite": f"/ {len(self.I)}"})
        return k
