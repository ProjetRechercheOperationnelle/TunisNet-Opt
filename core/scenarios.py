"""Scénarios de planification et de panne.

Responsable : Membre 3.

Un scénario = un type + une liste de modifications (`modifs`), appliquées aux tables
d'entrée de la base le temps du calcul, puis annulées : data/raw/ et les autres scénarios
ne sont jamais touchés. Les sorties sont écrites sous l'identifiant du scénario.
- reference / planification : appliquer les modifs puis chaîne complète (M1 -> M7) ;
- panne : réseau gelé au scénario de référence (settings: scenario_reference), panne
  appliquée, chaîne d'exploitation (M1 en mode exploitation -> M5 -> M6 -> M7).

Format des modifs :
- {"table": "parametres", "cle": "budget_dt", "facteur": 0.7}          multiplie une valeur de parametres
- {"table": T, "colonne": C, "facteur": f}                              multiplie toute une colonne
- {"table": T, "colonne": C, "valeur": v}                               remplace toute une colonne
  toute autre clé filtre les lignes, ex. {"table": "periodes", "colonne": "croissance", "t": 2, "facteur": 1.2}
- {"panne_site": "S09" | ["S09", ...] | None}                            D1 : sites en panne (M1)
- {"coupure_lien": "L12" | None}                                        D2 : fibre coupée (M5)
- {"coupure_electrique": {"delegation": "...", "duree_h": 8}}           D3 : délestage (M6)
None = choix automatique sur le scénario de référence : site qui sert le plus d'abonnés,
lien de la dernière phase de M3 le plus chargé, délégation de ce même site (D3).
"""
from __future__ import annotations

import json
from typing import Callable

import pandas as pd

from core.config import settings
from core.db import Database

# Les 6 scénarios du rapport (section 6.1 de la doc).
SCENARIOS_PREDEFINIS = {
    "S0": {"type": "reference", "description": "Données par défaut", "modifs": []},
    "P1": {"type": "planification", "description": "Budget de M1 -30 %",
           "modifs": [{"table": "parametres", "cle": "budget_dt", "facteur": 0.7}]},
    "P2": {"type": "planification", "description": "Coûts d'installation et de fibre x1,3",
           "modifs": [{"table": "sites_candidats", "colonne": "cout_install", "facteur": 1.3},
                      {"table": "liens_candidats", "colonne": "cout_fixe", "facteur": 1.3},
                      {"table": "liens_candidats", "colonne": "cout_capa", "facteur": 1.3}]},
    "P3": {"type": "planification", "description": "Demande x1,3 et croissance phase 2 plus forte",
           "modifs": [{"table": "zones_demande", "colonne": "nb_users", "facteur": 1.3},
                      {"table": "periodes", "colonne": "croissance", "t": 2, "facteur": 1.2}]},
    "D1": {"type": "panne", "description": "Panne d'une antenne", "modifs": [{"panne_site": None}]},
    "D2": {"type": "panne", "description": "Coupure d'une fibre", "modifs": [{"coupure_lien": None}]},
    "D3": {"type": "panne", "description": "Coupure d'électricité 8 h sur une délégation",
           "modifs": [{"coupure_electrique": {"delegation": None, "duree_h": 8}}]},
}

CLES_PANNE = {"panne_site", "coupure_lien", "coupure_electrique"}
CLES_MODIF = {"table", "cle", "colonne", "facteur", "valeur"}
ENTIERES = {"nb_users", "capa_users", "existant", "sensible", "en_alarme", "dispo_reseau"}


# ---------------------------------------------------------------------- modifications des entrées
def appliquer_modifs(db: Database, scenario_id: str, modifs: list[dict]) -> dict[str, pd.DataFrame]:
    """Applique les modifs de tables ; renvoie une sauvegarde des tables touchées,
    à passer à restaurer(). Les modifs de panne sont ignorées ici (voir params_panne)."""
    sauvegarde: dict[str, pd.DataFrame] = {}
    for mod in modifs:
        if CLES_PANNE & mod.keys():
            continue
        table = mod["table"]
        if table not in sauvegarde:
            sauvegarde[table] = db.lire(table)
        df = db.lire(table)
        if table == "parametres":
            ligne = df.cle == mod["cle"]
            if not ligne.any():
                raise KeyError(f"Scénario {scenario_id} : paramètre « {mod['cle']} » absent de la table parametres.")
            ancienne = float(df.loc[ligne, "valeur"].iloc[0])
            nouvelle = ancienne * mod["facteur"] if "facteur" in mod else float(mod["valeur"])
            df.loc[ligne, "valeur"] = repr(nouvelle)
        else:
            col = mod["colonne"]
            if col not in df.columns:
                raise KeyError(f"Scénario {scenario_id} : colonne « {col} » absente de la table {table}.")
            lignes = pd.Series(True, index=df.index)
            for cle, val in mod.items():
                if cle not in CLES_MODIF:
                    lignes &= df[cle] == val
            if "facteur" in mod:
                df[col] = df[col].astype(float)
                df.loc[lignes, col] = df.loc[lignes, col] * mod["facteur"]
            else:
                df.loc[lignes, col] = mod["valeur"]
            if col in ENTIERES:
                df[col] = df[col].round().astype(int)
        db.remplacer_entree(table, df)
    return sauvegarde


def restaurer(db: Database, sauvegarde: dict[str, pd.DataFrame]) -> None:
    for table, df in sauvegarde.items():
        db.remplacer_entree(table, df)


# ---------------------------------------------------------------------- pannes
def _defaut_site(db: Database, base: str) -> list[str]:
    out = db.lire("out_m1", base)
    zones = out[(out.type == "zone") & out.site_id.notna()]
    if zones.empty:
        raise ValueError(f"Panne d'antenne : aucun site ouvert dans le scénario « {base} ».")
    return [zones.groupby("site_id").abonnes.sum().idxmax()]


def _defaut_lien(db: Database, base: str) -> str:
    out = db.lire("out_m3", base)
    if out.empty:
        raise ValueError(f"Coupure de fibre : M3 n'a pas été résolu pour le scénario « {base} ».")
    der = out[(out.t == out.t.max()) & (out.actif == 1)]
    return der.sort_values("flux_gbps").link_id.iloc[-1]


def _defaut_delegation(db: Database, base: str) -> str:
    """Délégation du site qui sert le plus d'abonnés : la coupure touche au moins un site ouvert."""
    from modules.m6_energie.model import delegation_des_sites
    site = _defaut_site(db, base)[0]
    return delegation_des_sites(db, base, [site])[site]


def params_panne(db: Database, modifs: list[dict], base: str) -> tuple[dict[str, dict], list[dict]]:
    """Traduit les modifs de panne en paramètres de modules (chaîne d'exploitation).
    Renvoie aussi les modifs avec les choix automatiques résolus (pour la table `scenarios`)."""
    if db.lire("out_m1", base).empty:
        raise ValueError(f"Scénario de panne : lancer d'abord le scénario de référence « {base} ».")
    params: dict[str, dict] = {nom: {"base_scenario_id": base} for nom in ("M1", "M5", "M6", "M7")}
    params["M1"]["mode"] = "exploitation"
    resolues: list[dict] = []
    for mod in modifs:
        if "panne_site" in mod:
            sites = mod["panne_site"] or _defaut_site(db, base)
            params["M1"]["sites_en_panne"] = [sites] if isinstance(sites, str) else list(sites)
            resolues.append({"panne_site": params["M1"]["sites_en_panne"]})
        if "coupure_lien" in mod:
            params["M5"]["liens_coupes"] = [mod["coupure_lien"] or _defaut_lien(db, base)]
            resolues.append({"coupure_lien": params["M5"]["liens_coupes"][0]})
        if "coupure_electrique" in mod:
            c = dict(mod["coupure_electrique"])
            c["delegation"] = c.get("delegation") or _defaut_delegation(db, base)
            params["M6"]["coupure_electrique"] = c
            resolues.append({"coupure_electrique": c})
    return params, resolues


# ---------------------------------------------------------------------- lancement
def definition(db: Database, scenario_id: str) -> dict:
    """Scénario prédéfini, sinon scénario enregistré dans la table `scenarios`."""
    if scenario_id in SCENARIOS_PREDEFINIS:
        return SCENARIOS_PREDEFINIS[scenario_id]
    sc = db.lire("scenarios")
    ligne = sc[sc.scenario_id == scenario_id]
    if ligne.empty:
        raise KeyError(f"Scénario « {scenario_id} » inconnu.")
    r = ligne.iloc[0]
    return {"type": r.type, "description": r.description, "modifs": json.loads(r.modifs_json or "[]")}


def enregistrer(db: Database, scenario_id: str, type_: str, description: str, modifs: list[dict],
                base_scenario_id: str | None = None) -> None:
    sc = db.lire("scenarios")
    sc = sc[sc.scenario_id != scenario_id]
    ligne = pd.DataFrame([{"scenario_id": scenario_id, "type": type_, "description": description,
                           "modifs_json": json.dumps(modifs, ensure_ascii=False),
                           "base_scenario_id": base_scenario_id}])
    db.remplacer_entree("scenarios", pd.concat([sc, ligne], ignore_index=True))


def lancer_scenario(db: Database, scenario_id: str, params: dict[str, dict] | None = None,
                    progression: Callable | None = None) -> list:
    """Planification -> chaîne 'complete' ; panne -> chaîne 'exploitation' sur le réseau de référence."""
    from core.pipeline import executer_chaine

    d = definition(db, scenario_id)
    params = {k: dict(v) for k, v in (params or {}).items()}
    if d["type"] == "panne":
        base = settings()["scenario_reference"]
        panne, resolues = params_panne(db, d["modifs"], base)
        for nom, p in panne.items():
            params[nom] = p | params.get(nom, {})
        enregistrer(db, scenario_id, d["type"], d["description"], resolues, base)
        return executer_chaine(db, scenario_id, "exploitation", params, progression)

    enregistrer(db, scenario_id, d["type"], d["description"], d["modifs"])
    sauvegarde = appliquer_modifs(db, scenario_id, d["modifs"])
    try:
        return executer_chaine(db, scenario_id, "complete", params, progression)
    finally:
        restaurer(db, sauvegarde)
