"""Onglet M3 · Backbone fibre multi-période (Membre 3).

Paramètres → bouton Résoudre → statut, KPI, carte du backbone (liens actifs, épaisseur
proportionnelle à la capacité, choix de la phase), capacité par phase, tables et export.
M3 lit la demande écrite par M1 pour le même scénario.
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
from modules.m3_backbone.model import M3Backbone

ROUGE, BLEU, VERT, GRIS, NOIR, ORANGE = "#C62828", "#1565C0", "#2E7D32", "#9E9E9E", "#212121", "#EF6C00"
STYLE_NOEUD = {"coeur": (ROUGE, 11, "Cœur"), "agregation": (BLEU, 9, "Agrégation"),
               "passerelle": (VERT, 9, "Passerelle")}

_N = st.column_config.NumberColumn
COLONNES = {
    "link_id": "Lien", "u": "Extrémité 1", "v": "Extrémité 2",
    "longueur_km": _N("Longueur (km)", format="%.1f"),
    "cout_fixe": _N("Coût fixe (DT)", format="localized"),
    "actif_1": st.column_config.CheckboxColumn("Actif phase 1"),
    "actif_2": st.column_config.CheckboxColumn("Actif phase 2"),
    "capacite_gbps_1": _N("Capacité phase 1 (Gbps)", format="%.2f"),
    "capacite_gbps_2": _N("Capacité phase 2 (Gbps)", format="%.2f"),
    "flux_gbps_1": _N("Flux phase 1 (Gbps)", format="%.2f"),
    "flux_gbps_2": _N("Flux phase 2 (Gbps)", format="%.2f"),
}


def _scenarios_avec_demande(db: Database) -> list[str]:
    return sorted(db.lire("demande").scenario_id.unique())


def _derniers_runs(db: Database, scenario: str) -> tuple[pd.Series | None, pd.Series | None]:
    runs = db.lire("runs", scenario)
    runs = runs[runs.module == "M3"].sort_values("run_id")
    ok = runs[runs.statut.isin(["optimal", "limite_temps_solution"])]
    return (None if runs.empty else runs.iloc[-1]), (None if ok.empty else ok.iloc[-1])


# ---------------------------------------------------------------------- formulaire
def _formulaire(db: Database) -> None:
    p = db.parametres()
    scenarios = _scenarios_avec_demande(db)
    if not scenarios:
        st.warning("M3 a besoin de la demande par site : résoudre d'abord M1 (onglet M1 Antennes).")
        return

    c1, c2, c3 = st.columns(3)
    scenario = c1.selectbox("Scénario (demande de M1)", scenarios, key="m3_scenario",
                            index=scenarios.index("S0") if "S0" in scenarios else 0)
    theta = c2.slider("Marge de sécurité θ", 0.0, 0.5, float(p["marge_theta"]), 0.05, key="m3_theta",
                      help="Un lien n'est chargé qu'à (1 − θ) de sa capacité installée.")
    e = c2.number_input("Coût d'exploitation (DT par Gbps et par phase)", 0, 10_000,
                        int(p["cout_exploitation_gbps"]), 50, key="m3_e")
    dem = set(db.lire("demande", scenario).site_id)
    noeuds = set(db.lire("noeuds_backbone").node_id) | dem
    liens = db.lire("liens_candidats")
    utilisables = sorted(liens[liens.u.isin(noeuds) & liens.v.isin(noeuds)].link_id)
    interdits = c3.multiselect("Liens interdits (tracé impossible, coupure)", utilisables, key="m3_interdits",
                               help="Ces liens candidats sont retirés du modèle.")

    if st.button("Résoudre M3", type="primary", key="m3_go"):
        params = {"marge_theta": theta, "cout_exploitation_gbps": e}
        if interdits:
            params["liens_interdits"] = interdits
        with st.spinner("Résolution Gurobi…"):
            r = M3Backbone(db, scenario, params).executer()
        if r.ok:
            st.toast(f"M3 · {scenario} résolu en {r.temps_s:.2f} s")


# ---------------------------------------------------------------------- graphiques
def _carte(noeuds: pd.DataFrame, sites: pd.DataFrame, liens: pd.DataFrame, phase: int) -> folium.Map:
    m = carte_tunis(zoom=11)
    pos = pd.concat([noeuds[["lat", "lon"]], sites[["lat", "lon"]]])
    sol = liens[liens.t == phase]
    cmax = max(float(sol.capacite_gbps.max()), 1e-9)
    for _, l in sol.iterrows():
        if not (l.u in pos.index and l.v in pos.index):
            continue
        pts = [(pos.lat[l.u], pos.lon[l.u]), (pos.lat[l.v], pos.lon[l.v])]
        if l.actif:
            nouveau = phase > 1 and not l.actif_avant
            folium.PolyLine(pts, color=ORANGE if nouveau else NOIR, weight=2 + 8 * l.capacite_gbps / cmax,
                            opacity=0.85,
                            tooltip=f"<b>{l.link_id}</b> {l.u} – {l.v} · {l.longueur_km:.1f} km<br>"
                                    f"capacité {l.capacite_gbps:.2f} Gbps · flux {l.flux_gbps:.2f} Gbps"
                                    f"{'<br>construit en phase ' + str(phase) if nouveau else ''}").add_to(m)
        else:
            folium.PolyLine(pts, color=GRIS, weight=1, opacity=0.6, dash_array="4 6",
                            tooltip=f"{l.link_id} (non construit) · {l.cout_fixe:,.0f} DT".replace(",", " ")
                            ).add_to(m)
    for sid, s in sites.iterrows():
        folium.CircleMarker((s.lat, s.lon), radius=5, color="white", weight=1, fill=True, fill_color=GRIS,
                            fill_opacity=1, tooltip=f"{sid} · {s.demande_mbps:,.0f} Mbps".replace(",", " ")
                            ).add_to(m)
    for nid, n in noeuds.iterrows():
        couleur, rayon, libelle = STYLE_NOEUD.get(n.type, (BLEU, 9, n.type))
        sortie = f" · sortie {n.capa_sortie_gbps:.0f} Gbps" if pd.notna(n.capa_sortie_gbps) else ""
        folium.CircleMarker((n.lat, n.lon), radius=rayon, color="white", weight=2, fill=True, fill_color=couleur,
                            fill_opacity=1, tooltip=f"<b>{nid}</b> · {libelle}{sortie}").add_to(m)
    return cadrer(m, pos.lat, pos.lon)


def _graphe_capacite(liens: pd.DataFrame, T: list[int]) -> go.Figure:
    actifs = liens[liens.actif == 1]
    ordre = (actifs[actifs.t == T[-1]].sort_values("capacite_gbps", ascending=False).link_id.tolist())
    fig = go.Figure()
    for t, couleur in zip(T, [BLEU, ORANGE, VERT, ROUGE]):
        d = actifs[actifs.t == t].set_index("link_id").reindex(ordre)
        fig.add_trace(go.Bar(x=ordre, y=d.capacite_gbps, name=f"Capacité phase {t}", marker_color=couleur,
                             hovertemplate="%{x} : %{y:.2f} Gbps<extra></extra>"))
    fig.update_layout(barmode="group", legend=dict(orientation="h", y=-0.2))
    fig.update_yaxes(title="Gbps")
    return mise_en_forme(fig, "Capacité installée par lien actif")


# ---------------------------------------------------------------------- affichage
def _resultats(db: Database, scenario: str) -> None:
    dernier, ok = _derniers_runs(db, scenario)
    if dernier is None:
        st.info(f"Aucun run M3 pour le scénario « {scenario} ».")
        return
    if dernier.statut == "optimal":
        st.success(f"Scénario {scenario} : solution optimale en {dernier.temps_s:.2f} s.")
    elif dernier.statut == "limite_temps_solution":
        st.warning(f"Scénario {scenario} : {dernier.message}")
    else:
        st.error(dernier.message or dernier.statut)
    out = db.lire("out_m3", scenario)
    if ok is None or out.empty:
        return
    if dernier.statut not in ("optimal", "limite_temps_solution"):
        st.caption("Ci-dessous : la dernière solution valide de ce scénario.")

    afficher_kpis(json.loads(ok.kpi_json), par_ligne=4)
    st.caption("Utilisation moyenne : flux / capacité installée. Elle vaut 1 − θ, car la capacité payée "
               "au Gbps est ajustée au plus juste. Borne PL : relaxation continue (liens « fractionnaires » "
               "autorisés) ; l'écart d'intégralité vient surtout des coûts fixes des liens.")

    T = sorted(int(t) for t in out.t.unique())
    cand = db.lire("liens_candidats").set_index("link_id")
    liens = out.join(cand[["u", "v", "longueur_km", "cout_fixe"]], on="link_id")
    avant = liens.assign(t=liens.t + 1).set_index(["link_id", "t"]).actif.rename("actif_avant")
    liens = liens.join(avant, on=["link_id", "t"]).fillna({"actif_avant": 0})
    noeuds = db.lire("noeuds_backbone").set_index("node_id")
    dem = db.lire("demande", scenario).set_index("site_id")
    sites = db.lire("sites_candidats").set_index("site_id").join(dem.demande_mbps, how="inner")

    gauche, droite = st.columns([3, 2])
    with gauche:
        phase = st.radio("Phase affichée", T, index=len(T) - 1, horizontal=True, key=f"m3_phase_{scenario}",
                         format_func=lambda t: f"Phase {t}")
        st_folium(_carte(noeuds, sites, liens, phase), height=560, use_container_width=True, returned_objects=[],
                  key=f"m3_carte_{scenario}_{phase}")
        st.caption("Nœuds : rouge = cœur (sortie vers Internet), bleu = agrégation, gris = stations ouvertes par M1. "
                   "Liens : épaisseur proportionnelle à la capacité installée ; orange = construit dans cette phase ; "
                   "pointillés gris = candidats non construits.")
    with droite:
        st.plotly_chart(_graphe_capacite(liens, T), use_container_width=True)

    large = liens.pivot_table(index="link_id", columns="t", values=["actif", "capacite_gbps", "flux_gbps"])
    large.columns = [f"{c}_{t}" for c, t in large.columns]
    tab = cand[["u", "v", "longueur_km", "cout_fixe"]].join(large, how="inner").reset_index()
    tab = tab.sort_values([f"actif_{T[-1]}", f"capacite_gbps_{T[-1]}"], ascending=False)
    for t in T:
        tab[f"actif_{t}"] = tab[f"actif_{t}"].astype(bool)
    with st.expander("Table de résultats"):
        st.dataframe(tab, use_container_width=True, hide_index=True, column_config=COLONNES)
    st.download_button("Exporter en Excel", key=f"m3_export_{scenario}",
                       data=vers_excel({"liens": tab, "out_m3": out.drop(columns="scenario_id")}),
                       file_name=f"M3_{scenario}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def afficher(db: Database) -> None:
    _formulaire(db)
    st.divider()
    scenario = st.session_state.get("m3_scenario")
    if scenario:
        _resultats(db, scenario)
