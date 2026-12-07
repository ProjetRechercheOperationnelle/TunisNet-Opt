"""Onglet M4 · Sécurisation contre la coupure d'un lien (Membre 4).

Paramètres → bouton Résoudre → statut, KPI, carte du réseau sécurisé (liens de M3, secours
construits, sites protégés ou non), trafic non protégé par coupure et par site, tables et export.
M4 lit le réseau de M3 (dernière phase) pour le même scénario.
"""
from __future__ import annotations

import json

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
from modules.m4_securisation.model import M4Securisation

ROUGE, BLEU, VERT, GRIS, NOIR, ORANGE = "#C62828", "#1565C0", "#2E7D32", "#9E9E9E", "#212121", "#EF6C00"
STYLE_NOEUD = {"coeur": (ROUGE, 11, "Cœur"), "agregation": (BLEU, 9, "Agrégation"),
               "passerelle": (VERT, 9, "Passerelle")}

_N = st.column_config.NumberColumn
COLONNES = {
    "link_id": "Lien", "u": "Extrémité 1", "v": "Extrémité 2", "role": "Rôle",
    "cout_fixe": _N("Coût fixe (DT)", format="localized"),
    "capacite_m3": _N("Capacité M3 (Gbps)", format="%.2f"),
    "capa_ajoutee_gbps": _N("Capacité ajoutée (Gbps)", format="%.2f"),
    "coupure_link_id": "Lien coupé", "site_id": "Site",
    "non_protege_mbps": _N("Non protégé (Mbps)", format="%.1f"),
}


def _scenarios_avec_m3(db: Database) -> list[str]:
    return sorted(db.lire("out_m3").scenario_id.unique())


def _derniers_runs(db: Database, scenario: str) -> tuple[pd.Series | None, pd.Series | None]:
    runs = db.lire("runs", scenario)
    runs = runs[runs.module == "M4"].sort_values("run_id")
    ok = runs[runs.statut.isin(["optimal", "limite_temps_solution"])]
    return (None if runs.empty else runs.iloc[-1]), (None if ok.empty else ok.iloc[-1])


# ---------------------------------------------------------------------- formulaire
def _formulaire(db: Database) -> None:
    p = db.parametres()
    scenarios = _scenarios_avec_m3(db)
    if not scenarios:
        st.warning("M4 sécurise le réseau de M3 : résoudre d'abord M1 puis M3.")
        return

    c1, c2, c3 = st.columns(3)
    scenario = c1.selectbox("Scénario (réseau de M3)", scenarios, key="m4_scenario",
                            index=scenarios.index("S0") if "S0" in scenarios else 0)
    penalite = c2.number_input("Pénalité (DT par Gbps non protégé et par coupure)", 0, 100_000_000,
                               int(float(p["penalite_non_protege"])), 50_000, key="m4_penalite",
                               help="Au-delà du coût d'un lien de secours, M4 préfère construire le secours.")
    part = c2.slider("Part protégée des sites ordinaires", 0.0, 1.0, float(p["part_protegee_defaut"]), 0.05,
                     key="m4_part", help="Les sites qui servent une zone sensible sont protégés à 100 %, "
                                         "dès qu'un chemin de secours existe.")
    out3 = db.lire("out_m3", scenario)
    actifs = sorted(out3[(out3.t == out3.t.max()) & (out3.actif == 1)].link_id)
    coupures = c3.multiselect("Coupures étudiées (vide = toutes)", actifs, key="m4_coupures",
                              help="Liens actifs de M3 en dernière phase dont on simule la coupure.")

    if st.button("Résoudre M4", type="primary", key="m4_go"):
        params = {"penalite_non_protege": penalite, "part_protegee_defaut": part}
        if coupures:
            params["coupures"] = coupures
        with st.spinner("Résolution Gurobi…"):
            r = M4Securisation(db, scenario, params).executer()
        if r.ok:
            st.toast(f"M4 · {scenario} résolu en {r.temps_s:.2f} s")


# ---------------------------------------------------------------------- graphiques
def _carte(noeuds: pd.DataFrame, sites: pd.DataFrame, liens: pd.DataFrame) -> folium.Map:
    m = carte_tunis(zoom=11)
    pos = pd.concat([noeuds[["lat", "lon"]], sites[["lat", "lon"]]])
    for _, l in liens.iterrows():
        if not (l.u in pos.index and l.v in pos.index):
            continue
        pts = [(pos.lat[l.u], pos.lon[l.u]), (pos.lat[l.v], pos.lon[l.v])]
        ajout = f"<br>+ {l.capa_ajoutee_gbps:.2f} Gbps ajoutés" if l.capa_ajoutee_gbps > 1e-6 else ""
        if l.role == "M3":
            folium.PolyLine(pts, color=NOIR, weight=3 + (3 if ajout else 0), opacity=0.85,
                            tooltip=f"<b>{l.link_id}</b> {l.u} – {l.v} · réseau M3 · "
                                    f"{l.capacite_m3:.2f} Gbps{ajout}").add_to(m)
        elif l.role == "Secours construit":
            folium.PolyLine(pts, color=ORANGE, weight=5, opacity=0.95,
                            tooltip=f"<b>{l.link_id}</b> {l.u} – {l.v} · secours construit · "
                                    f"{l.cout_fixe:,.0f} DT{ajout}".replace(",", " ")).add_to(m)
        else:
            folium.PolyLine(pts, color=GRIS, weight=1, opacity=0.5, dash_array="4 6",
                            tooltip=f"{l.link_id} (non construit) · {l.cout_fixe:,.0f} DT".replace(",", " ")
                            ).add_to(m)
    for sid, s in sites.iterrows():
        couleur = ROUGE if s.non_protege_mbps > 1e-3 else VERT
        etat = (f"non protégeable · jusqu'à {s.non_protege_mbps:,.0f} Mbps coupés".replace(",", " ")
                if s.non_protege_mbps > 1e-3 else "protégé contre toute coupure")
        folium.CircleMarker((s.lat, s.lon), radius=7 if s.sensible else 5, color=NOIR if s.sensible else "white",
                            weight=2, fill=True, fill_color=couleur, fill_opacity=1,
                            tooltip=f"<b>{sid}</b>{' · sensible' if s.sensible else ''} · {etat}").add_to(m)
    for nid, n in noeuds.iterrows():
        couleur, rayon, libelle = STYLE_NOEUD.get(n.type, (BLEU, 9, n.type))
        folium.CircleMarker((n.lat, n.lon), radius=rayon, color="white", weight=2, fill=True, fill_color=couleur,
                            fill_opacity=1, tooltip=f"<b>{nid}</b> · {libelle}").add_to(m)
    return cadrer(m, pos.lat, pos.lon)


def _graphe_coupures(coupures: pd.DataFrame) -> go.Figure:
    par = coupures.groupby("coupure_link_id").non_protege_mbps.sum().sort_values(ascending=False)
    fig = go.Figure(go.Bar(x=par.index, y=par.values, marker_color=[ROUGE if v > 1e-3 else VERT for v in par],
                           hovertemplate="Coupure de %{x} : %{y:.0f} Mbps non protégés<extra></extra>"))
    fig.update_yaxes(title="Mbps non protégés")
    return mise_en_forme(fig, "Trafic non protégé par coupure")


def _carte_chaleur(coupures: pd.DataFrame) -> go.Figure | None:
    touches = coupures[coupures.non_protege_mbps > 1e-3]
    if touches.empty:
        return None
    t = touches.pivot_table(index="site_id", columns="coupure_link_id", values="non_protege_mbps", fill_value=0)
    fig = go.Figure(go.Heatmap(z=t.values, x=t.columns, y=t.index, colorscale="Reds",
                               hovertemplate="Coupure %{x}, site %{y} : %{z:.0f} Mbps<extra></extra>",
                               colorbar=dict(title="Mbps")))
    return mise_en_forme(fig, "Sites touchés par chaque coupure")


# ---------------------------------------------------------------------- affichage
def _resultats(db: Database, scenario: str) -> None:
    dernier, ok = _derniers_runs(db, scenario)
    if dernier is None:
        st.info(f"Aucun run M4 pour le scénario « {scenario} ».")
        return
    if dernier.statut == "optimal":
        st.success(f"Scénario {scenario} : solution optimale en {dernier.temps_s:.2f} s.")
    elif dernier.statut == "limite_temps_solution":
        st.warning(f"Scénario {scenario} : {dernier.message}")
    else:
        st.error(dernier.message or dernier.statut)
    out = db.lire("out_m4", scenario)
    if ok is None or out.empty:
        return
    if dernier.statut not in ("optimal", "limite_temps_solution"):
        st.caption("Ci-dessous : la dernière solution valide de ce scénario.")

    afficher_kpis(json.loads(ok.kpi_json), par_ligne=4)
    st.caption("Une seule fibre coupée à la fois. « Sans M4 » : le même calcul sur le réseau de M3 seul. "
               "Un site non protégeable perd du trafic pour au moins une coupure : soit aucun chemin de "
               "rechange n'existe, soit le secours coûte plus que la pénalité. M7 donne un bonus de priorité "
               "à ces sites.")

    cand = db.lire("liens_candidats").set_index("link_id")
    out3 = db.lire("out_m3", scenario)
    der = out3[out3.t == out3.t.max()].set_index("link_id")
    liens = out[out.type == "lien"].join(cand[["u", "v", "cout_fixe"]], on="link_id")
    liens["capacite_m3"] = liens.link_id.map(der.capacite_gbps).where(liens.secours_construit.isna(), 0.0)
    liens["role"] = liens.secours_construit.map({1: "Secours construit", 0: "Candidat"}).fillna("M3")
    coupures = out[out.type == "coupure"][["coupure_link_id", "site_id", "non_protege_mbps"]]

    zones = db.lire("zones_demande").set_index("zone_id")
    out1 = db.lire("out_m1", scenario)
    servies = out1[(out1.type == "zone") & out1.site_id.notna()]
    sensibles = set(servies[servies.zone_id.map(zones.sensible).fillna(0) == 1].site_id)
    pire = coupures.groupby("site_id").non_protege_mbps.max()
    sites = db.lire("sites_candidats").set_index("site_id").join(pire, how="inner")
    sites["sensible"] = sites.index.isin(sensibles)
    noeuds = db.lire("noeuds_backbone").set_index("node_id")

    gauche, droite = st.columns([3, 2])
    with gauche:
        st_folium(_carte(noeuds, sites, liens), height=560, use_container_width=True, returned_objects=[],
                  key=f"m4_carte_{scenario}")
        st.caption("Liens : noir = réseau de M3 (plus épais si M4 y ajoute de la capacité), orange = secours "
                   "construit par M4, pointillés gris = candidats non retenus. Sites : vert = protégé contre "
                   "toute coupure, rouge = non protégeable ; contour noir = site sensible.")
    with droite:
        st.plotly_chart(_graphe_coupures(coupures), use_container_width=True)
        chaleur = _carte_chaleur(coupures)
        if chaleur is not None:
            st.plotly_chart(chaleur, use_container_width=True)

    tab_liens = liens[(liens.role != "Candidat") | (liens.capa_ajoutee_gbps > 1e-6)][
        ["link_id", "u", "v", "role", "cout_fixe", "capacite_m3", "capa_ajoutee_gbps"]
    ].sort_values(["role", "link_id"], ascending=[False, True])
    tab_coup = coupures[coupures.non_protege_mbps > 1e-3].sort_values("non_protege_mbps", ascending=False)
    with st.expander("Table de résultats"):
        st.dataframe(tab_liens, use_container_width=True, hide_index=True, column_config=COLONNES)
        st.dataframe(tab_coup, use_container_width=True, hide_index=True, column_config=COLONNES)
    st.download_button("Exporter en Excel", key=f"m4_export_{scenario}",
                       data=vers_excel({"liens": tab_liens, "coupures": coupures,
                                        "out_m4": out.drop(columns="scenario_id")}),
                       file_name=f"M4_{scenario}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def afficher(db: Database) -> None:
    _formulaire(db)
    st.divider()
    scenario = st.session_state.get("m4_scenario")
    if scenario:
        _resultats(db, scenario)
