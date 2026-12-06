"""Onglet M1 · Antennes et affectation des abonnés (Membre 1).

Paramètres → bouton Résoudre → statut, KPI, carte (sites, portées, rattachements),
charge par site, tables et export. Les résultats affichés sont relus dans la base
(out_m1, runs) : ils restent visibles après un rechargement de la page.
"""
from __future__ import annotations

import json
import math

import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from app.components.cartes import cadrer, carte_tunis
from app.components.export import vers_excel
from app.components.graphiques import mise_en_forme
from app.components.kpi import afficher_kpis
from core.db import Database
from modules.m1_antennes.model import M1Antennes

VERT, ORANGE, ROUGE, GRIS, BLEU, VIOLET = "#2E7D32", "#F9A825", "#C62828", "#9E9E9E", "#1565C0", "#6A1B9A"


_N = st.column_config.NumberColumn
COLONNES = {
    "site_id": "Site", "zone_id": "Zone", "delegation": "Délégation",
    "ouvert": st.column_config.CheckboxColumn("Ouvert"),
    "existant": st.column_config.CheckboxColumn("Existant"),
    "sensible": st.column_config.CheckboxColumn("Sensible"),
    "abonnes": _N("Abonnés", format="localized"),
    "capa_users": _N("Capacité (abonnés)", format="localized"),
    "demande_mbps": _N("Demande (Mbps)", format="%.0f"),
    "capa_mbps": _N("Capacité radio (Mbps)", format="%.0f"),
    "taux_charge": _N("Charge", format="percent"),
    "portee_km": _N("Portée (km)", format="%.1f"),
    "cout_install": _N("Coût (DT)", format="localized"),
}


def couleur_charge(taux: float) -> str:
    return VERT if taux < 0.6 else ORANGE if taux < 0.8 else ROUGE


# ---------------------------------------------------------------------- données
def _scenarios_resolus(db: Database) -> list[str]:
    return sorted(db.lire("out_m1").scenario_id.unique())


def _dernier_run(db: Database, scenario: str) -> pd.Series | None:
    runs = db.lire("runs", scenario)
    runs = runs[runs.module == "M1"]
    return None if runs.empty else runs.sort_values("run_id").iloc[-1]


def _dernier_run_ok(db: Database, scenario: str) -> pd.Series | None:
    runs = db.lire("runs", scenario)
    runs = runs[(runs.module == "M1") & runs.statut.isin(["optimal", "limite_temps_solution"])]
    return None if runs.empty else runs.sort_values("run_id").iloc[-1]


# ---------------------------------------------------------------------- formulaire
def _formulaire(db: Database) -> None:
    p = db.parametres()
    c1, c2 = st.columns([1, 2])
    mode = c1.radio("Mode", ["Planification", "Exploitation (panne)"], key="m1_mode",
                    help="Planification : M1 choisit les sites à ouvrir. Exploitation : le réseau d'un "
                         "scénario déjà résolu est gelé, moins les sites en panne ; seule l'affectation change.")
    exploitation = mode.startswith("Exploitation")
    scenario = c1.text_input("Identifiant du scénario", "D1" if exploitation else "S0", key="m1_scenario")

    params: dict = {}
    with c2:
        if exploitation:
            bases = _scenarios_resolus(db)
            if not bases:
                st.warning("Résoudre d'abord un scénario en mode planification (ex. S0).")
                return
            base = st.selectbox("Réseau de référence", bases,
                                index=bases.index("S0") if "S0" in bases else 0, key="m1_base")
            ref = db.lire("out_m1", base)
            ouverts = sorted(ref[(ref.type == "site") & (ref.ouvert == 1)].site_id)
            pannes = st.multiselect("Sites en panne", ouverts, key="m1_pannes")
            params = {"mode": "exploitation", "base_scenario_id": base, "sites_en_panne": pannes}
        else:
            a, b = st.columns(2)
            params["budget_dt"] = a.number_input("Budget (DT)", min_value=0, step=50_000,
                                                 value=int(p["budget_dt"]), key="m1_budget")
            params["nb_sites_max"] = b.number_input("Nombre maximal de sites", min_value=1, step=1,
                                                    value=int(p["nb_sites_max"]), key="m1_nbmax")
        params["taux_charge_max"] = st.slider("Taux de charge maximal ρ", 0.50, 1.00,
                                              float(p["taux_charge_max"]), 0.05, key="m1_rho")

    if st.button("Résoudre M1", type="primary", key="m1_go"):
        if exploitation and scenario == params["base_scenario_id"]:
            st.error("Choisir un identifiant différent du réseau de référence, sinon il serait écrasé.")
            return
        with st.spinner("Résolution Gurobi…"):
            r = M1Antennes(db, scenario, params).executer()
        st.session_state.setdefault("m1_params", {})[scenario] = params
        st.session_state["m1_affiche"] = scenario  # le statut (et l'IIS éventuel) s'affiche dessous
        if r.ok:
            st.toast(f"M1 · {scenario} résolu en {r.temps_s:.2f} s")


# ---------------------------------------------------------------------- affichage
def _statut(db: Database, scenario: str) -> bool:
    """Affiche le statut du dernier run ; renvoie True s'il y a une solution à montrer."""
    dernier = _dernier_run(db, scenario)
    a_solution = not db.lire("out_m1", scenario).empty
    if dernier is None:
        st.info(f"Aucun run M1 pour le scénario « {scenario} ».")
        return a_solution
    temps = f" en {dernier.temps_s:.2f} s" if pd.notna(dernier.temps_s) else ""
    if dernier.statut == "optimal":
        st.success(f"Scénario {scenario} : solution optimale{temps}.")
    elif dernier.statut == "limite_temps_solution":
        st.warning(f"Scénario {scenario} : {dernier.message}")
    else:
        st.error(dernier.message or dernier.statut)
        if a_solution:
            st.caption("Ci-dessous : la dernière solution valide de ce scénario.")
    return a_solution


def _carte(sites: pd.DataFrame, zones: pd.DataFrame) -> folium.Map:
    m = carte_tunis(zoom=11)
    ouverts = sites[sites.ouvert == 1]

    for _, s in ouverts.iterrows():
        folium.Circle((s.lat, s.lon), radius=s.portee_km * 1000, color=couleur_charge(s.taux_charge),
                      weight=1, fill=True, fill_opacity=0.04).add_to(m)

    for _, z in zones.iterrows():
        if pd.notna(z.site_id):
            s = sites.loc[z.site_id]
            folium.PolyLine([(z.lat, z.lon), (s.lat, s.lon)], color=GRIS, weight=1, opacity=0.7).add_to(m)

    for zid, z in zones.iterrows():
        servie = pd.notna(z.site_id)
        etat = f"rattachée à {z.site_id}" if servie else "NON SERVIE"
        folium.CircleMarker(
            (z.lat, z.lon), radius=3 + 2 * math.sqrt(z.abonnes / 1000),
            color=VIOLET if z.sensible else (BLEU if servie else ROUGE),
            weight=3 if z.sensible else 1, fill=True, fill_color=BLEU if servie else ROUGE, fill_opacity=0.6,
            tooltip=f"{zid} · {z.delegation}{' · sensible' if z.sensible else ''}<br>"
                    f"{int(z.abonnes):,} abonnés · {z.demande_mbps:,.0f} Mbps · {etat}".replace(",", " "),
        ).add_to(m)

    for sid, s in sites.iterrows():
        if s.ouvert:
            folium.CircleMarker(
                (s.lat, s.lon), radius=8, color="black" if s.existant else "white", weight=2,
                fill=True, fill_color=couleur_charge(s.taux_charge), fill_opacity=1,
                tooltip=f"<b>{sid}</b>{' (existant)' if s.existant else ''} · charge {s.taux_charge:.0%}<br>"
                        f"{int(s.abonnes):,} abonnés · {s.demande_mbps:,.0f} / {s.capa_mbps:,.0f} Mbps<br>"
                        f"portée {s.portee_km:.1f} km · coût {s.cout_install:,.0f} DT".replace(",", " "),
            ).add_to(m)
        else:
            folium.CircleMarker((s.lat, s.lon), radius=4, color=GRIS, fill=True, fill_opacity=0.8,
                                tooltip=f"{sid} (non ouvert) · coût {s.cout_install:,.0f} DT".replace(",", " ")
                                ).add_to(m)
    return cadrer(m, pd.concat([sites.lat, zones.lat]), pd.concat([sites.lon, zones.lon]))


def _graphe_charge(ouverts: pd.DataFrame, rho: float) -> go.Figure:
    o = ouverts.sort_values("taux_charge", ascending=False)
    fig = go.Figure(go.Bar(x=o.index, y=o.taux_charge * 100, marker_color=[couleur_charge(t) for t in o.taux_charge],
                           hovertemplate="%{x} : %{y:.1f} %<extra></extra>"))
    fig.add_hline(y=rho * 100, line_dash="dash", line_color=ROUGE, annotation_text=f"ρ = {rho:.0%}")
    fig.update_yaxes(title="Charge radio (%)", range=[0, 105])
    return mise_en_forme(fig, "Charge par site ouvert")


def _resultats(db: Database, scenario: str) -> None:
    out = db.lire("out_m1", scenario)
    cand = db.lire("sites_candidats").set_index("site_id")
    sites = out[out.type == "site"].set_index("site_id")[["ouvert", "abonnes", "demande_mbps", "taux_charge"]]
    sites = cand.join(sites, how="inner")
    zones = (db.lire("zones_demande").set_index("zone_id")[["delegation", "lat", "lon", "sensible"]]
             .join(out[out.type == "zone"].set_index("zone_id")[["site_id", "abonnes", "demande_mbps"]], how="inner"))

    run = _dernier_run_ok(db, scenario)
    if run is not None:
        afficher_kpis(json.loads(run.kpi_json), par_ligne=4)
        st.caption("Couverture borne PL : couverture de la relaxation continue (sites et rattachements "
                   "fractionnaires autorisés), borne supérieure de ce que peut atteindre le PLNE. "
                   "Écart d'intégralité : écart relatif entre l'objectif du PLNE et celui de la relaxation.")

    rho = st.session_state.get("m1_params", {}).get(scenario, {}).get(
        "taux_charge_max", db.parametres()["taux_charge_max"])
    gauche, droite = st.columns([3, 2])
    with gauche:
        st_folium(_carte(sites, zones), height=560, use_container_width=True, returned_objects=[],
                  key=f"m1_carte_{scenario}")
        st.caption("Sites : vert < 60 % de charge, orange < 80 %, rouge au-delà ; contour noir = site existant ; "
                   "gris = non ouvert. Zones : bleu = servie, rouge = non servie, contour violet = sensible. "
                   "Cercles : portée des sites ouverts.")
    with droite:
        st.plotly_chart(_graphe_charge(sites[sites.ouvert == 1], rho), use_container_width=True)
        non_servies = zones[zones.site_id.isna()]
        if len(non_servies):
            st.markdown(f"**Zones non servies ({len(non_servies)})**")
            st.dataframe(non_servies[["delegation", "abonnes", "demande_mbps"]], use_container_width=True,
                         column_config=COLONNES)

    tab_sites = sites.reset_index()[["site_id", "ouvert", "existant", "abonnes", "capa_users", "demande_mbps",
                                    "capa_mbps", "taux_charge", "portee_km", "cout_install"]]
    tab_zones = zones.reset_index()[["zone_id", "delegation", "sensible", "abonnes", "demande_mbps", "site_id"]]
    with st.expander("Tables de résultats"):
        st.dataframe(tab_sites, use_container_width=True, hide_index=True, column_config=COLONNES)
        st.dataframe(tab_zones, use_container_width=True, hide_index=True, column_config=COLONNES)
    st.download_button("Exporter en Excel", key=f"m1_export_{scenario}",
                       data=vers_excel({"sites": tab_sites, "zones": tab_zones,
                                        "demande": db.lire("demande", scenario)}),
                       file_name=f"M1_{scenario}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def afficher(db: Database) -> None:
    _formulaire(db)
    st.divider()

    options = set(_scenarios_resolus(db))
    if st.session_state.get("m1_affiche"):  # scénario qui vient d'être lancé, même infaisable
        options.add(st.session_state["m1_affiche"])
    if not options:
        st.info("Aucun résultat M1 pour l'instant : lancer une résolution.")
        return
    options = sorted(options)
    defaut = {} if "m1_affiche" in st.session_state else {"index": options.index("S0") if "S0" in options else 0}
    scenario = st.selectbox("Scénario affiché", options, key="m1_affiche", **defaut)
    if _statut(db, scenario):
        _resultats(db, scenario)
