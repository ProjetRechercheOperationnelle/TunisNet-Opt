"""Onglet M2 · Fréquences avec coût fixe des canaux (Membre 2).

Paramètres → bouton Résoudre → statut, KPI, graphe d'interférence (Plotly), matrice
station × canal, tables et export. M2 lit la demande écrite par M1 pour le même scénario.
"""
from __future__ import annotations

import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.components.export import vers_excel
from app.components.graphiques import mise_en_forme
from app.components.kpi import afficher_kpis
from core.db import Database
from modules.m2_frequences.model import M2Frequences, graphe_interference

ROUGE, ORANGE, GRIS = "#C62828", "#EF6C00", "#BDBDBD"


def _scenarios_avec_demande(db: Database) -> list[str]:
    return sorted(db.lire("demande").scenario_id.unique())


def _derniers_runs(db: Database, scenario: str) -> tuple[pd.Series | None, pd.Series | None]:
    runs = db.lire("runs", scenario)
    runs = runs[runs.module == "M2"].sort_values("run_id")
    ok = runs[runs.statut.isin(["optimal", "limite_temps_solution"])]
    return (None if runs.empty else runs.iloc[-1]), (None if ok.empty else ok.iloc[-1])


# ---------------------------------------------------------------------- formulaire
def _formulaire(db: Database) -> None:
    p = db.parametres()
    scenarios = _scenarios_avec_demande(db)
    if not scenarios:
        st.warning("M2 a besoin de la demande par site : résoudre d'abord M1 (onglet M1 Antennes).")
        return
    n_canaux = len(db.lire("canaux"))

    c1, c2, c3 = st.columns(3)
    scenario = c1.selectbox("Scénario (demande de M1)", scenarios, key="m2_scenario",
                            index=scenarios.index("S0") if "S0" in scenarios else 0)
    nb_dispo = c1.slider("Canaux disponibles", 1, n_canaux, n_canaux, key="m2_nbdispo",
                         help="N'utiliser que les k premiers canaux, pour tester un spectre plus serré.")
    d_h = c2.slider("d_h : interférence forte (km)", 1.0, 8.0, float(p["d_h_km"]), 0.5, key="m2_dh",
                    help="En dessous : même canal et canaux adjacents interdits.")
    d_s = c2.slider("d_s : interférence modérée (km)", 1.5, 12.0, float(p["d_s_km"]), 0.5, key="m2_ds",
                    help="Entre d_h et d_s : partager un canal est permis mais pénalisé.")
    n_max = c3.number_input("Canaux maximum par station", 1, n_canaux, int(p["n_max_canaux"]), key="m2_nmax")
    g = c3.number_input("Poids d'un conflit modéré à distance nulle (DT)", 0, 200_000,
                        int(p["poids_interference"]), 5_000, key="m2_g")

    if st.button("Résoudre M2", type="primary", key="m2_go"):
        if d_s <= d_h:
            st.error("d_s doit être supérieure à d_h.")
            return
        params = {"d_h_km": d_h, "d_s_km": d_s, "n_max_canaux": n_max, "poids_interference": g}
        if nb_dispo < n_canaux:
            params["nb_canaux_dispo"] = nb_dispo
        with st.spinner("Résolution Gurobi…"):
            r = M2Frequences(db, scenario, params).executer()
        st.session_state.setdefault("m2_params", {})[scenario] = params
        if r.ok:
            st.toast(f"M2 · {scenario} résolu en {r.temps_s:.2f} s")


# ---------------------------------------------------------------------- graphiques
def _graphe(sites: pd.DataFrame, canaux: dict[str, set], d_h: float, d_s: float) -> go.Figure:
    G = graphe_interference(sites, d_h, d_s)
    fig = go.Figure()
    traces = {"forte": ([], [], ROUGE, "solid", "Interférence forte (< d_h) : canaux séparés"),
              "moderee": ([], [], GRIS, "dot", "Interférence modérée, sans conflit"),
              "conflit": ([], [], ORANGE, "solid", "Conflit modéré : canal partagé")}
    for i, k, t in G.edges(data="type"):
        cle = "forte" if t == "forte" else ("conflit" if canaux.get(i, set()) & canaux.get(k, set()) else "moderee")
        xs, ys = traces[cle][0], traces[cle][1]
        xs += [sites.lon[i], sites.lon[k], None]
        ys += [sites.lat[i], sites.lat[k], None]
    for cle, (xs, ys, couleur, trait, nom) in traces.items():
        if xs:
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name=nom, hoverinfo="skip",
                                     line=dict(color=couleur, dash=trait, width=3 if cle != "moderee" else 1.5)))
    nb = [len(canaux.get(i, ())) for i in sites.index]
    fig.add_trace(go.Scatter(
        x=sites.lon, y=sites.lat, mode="markers+text", text=list(sites.index), textposition="top center",
        name="Station (couleur = nb de canaux)",
        marker=dict(size=16, color=nb, colorscale="Blues", cmin=0, cmax=max(nb + [1]),
                    line=dict(color="black", width=1), colorbar=dict(title="Canaux", thickness=12)),
        customdata=[", ".join(map(str, sorted(canaux.get(i, ())))) for i in sites.index],
        hovertemplate="%{text}<br>canaux : %{customdata}<extra></extra>"))
    fig.update_yaxes(scaleanchor="x", scaleratio=1 / 0.8, title="Latitude")
    fig.update_xaxes(title="Longitude")
    fig.update_layout(height=560, legend=dict(orientation="h", y=-0.15))
    return mise_en_forme(fig, "Graphe d'interférence des stations ouvertes")


def _matrice(canaux_df: pd.DataFrame, sites: list[str], couts: pd.Series) -> go.Figure:
    C = list(couts.index)
    z = [[1 if ((canaux_df.site_id == i) & (canaux_df.canal_id == c)).any() else 0 for c in C] for i in sites]
    fig = go.Figure(go.Heatmap(z=z, x=[f"c{c}" for c in C], y=sites, colorscale=[[0, "#F5F5F5"], [1, "#1565C0"]],
                               showscale=False, xgap=2, ygap=2,
                               hovertemplate="%{y} · %{x}<extra></extra>"))
    fig.update_xaxes(title="Canal (coût de licence en survol de l'axe)", side="top",
                     tickvals=[f"c{c}" for c in C],
                     ticktext=[f"c{c}<br>{couts[c] / 1000:.0f} k" for c in C])
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(height=max(300, 28 * len(sites) + 120))
    return mise_en_forme(fig, "Matrice station × canal")


# ---------------------------------------------------------------------- affichage
def _resultats(db: Database, scenario: str) -> None:
    dernier, ok = _derniers_runs(db, scenario)
    if dernier is None:
        st.info(f"Aucun run M2 pour le scénario « {scenario} ».")
        return
    if dernier.statut == "optimal":
        st.success(f"Scénario {scenario} : solution optimale en {dernier.temps_s:.2f} s.")
    elif dernier.statut == "limite_temps_solution":
        st.warning(f"Scénario {scenario} : {dernier.message}")
    else:
        st.error(dernier.message or dernier.statut)
    out = db.lire("out_m2", scenario)
    if ok is None or out.empty:
        return
    if dernier.statut not in ("optimal", "limite_temps_solution"):
        st.caption("Ci-dessous : la dernière solution valide de ce scénario.")

    afficher_kpis(json.loads(ok.kpi_json), par_ligne=4)
    p = db.parametres() | st.session_state.get("m2_params", {}).get(scenario, {})
    cand = db.lire("sites_candidats").set_index("site_id")
    sites_out = out[out.type == "site"].set_index("site_id")
    canaux_df = out[out.type == "canal"]
    canaux = canaux_df.groupby("site_id").canal_id.apply(lambda s: set(map(int, s))).to_dict()
    sites = cand.loc[sorted(sites_out.index), ["lat", "lon"]]
    couts = db.lire("canaux").set_index("canal_id").cout_activation

    gauche, droite = st.columns([3, 2])
    with gauche:
        st.plotly_chart(_graphe(sites, canaux, float(p["d_h_km"]), float(p["d_s_km"])), use_container_width=True)
    with droite:
        st.plotly_chart(_matrice(canaux_df, list(sites.index), couts), use_container_width=True)

    dem = db.lire("demande", scenario).set_index("site_id").demande_mbps
    tab = sites_out.join(dem).reset_index()
    tab["canaux"] = tab.site_id.map(lambda i: ", ".join(map(str, sorted(canaux.get(i, ())))))
    tab["taux_charge"] = tab.demande_mbps / tab.capa_radio_mbps
    tab = tab[["site_id", "nb_canaux", "canaux", "capa_radio_mbps", "demande_mbps", "taux_charge"]]
    with st.expander("Table de résultats"):
        st.dataframe(tab, use_container_width=True, hide_index=True, column_config={
            "site_id": "Station", "nb_canaux": "Nb de canaux", "canaux": "Canaux attribués",
            "capa_radio_mbps": st.column_config.NumberColumn("Capacité radio (Mbps)", format="%.0f"),
            "demande_mbps": st.column_config.NumberColumn("Demande M1 (Mbps)", format="%.0f"),
            "taux_charge": st.column_config.NumberColumn("Charge radio", format="percent")})
    st.download_button("Exporter en Excel", key=f"m2_export_{scenario}",
                       data=vers_excel({"stations": tab, "attributions": canaux_df[["site_id", "canal_id"]]}),
                       file_name=f"M2_{scenario}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def afficher(db: Database) -> None:
    _formulaire(db)
    st.divider()
    scenario = st.session_state.get("m2_scenario")
    if scenario:
        _resultats(db, scenario)
