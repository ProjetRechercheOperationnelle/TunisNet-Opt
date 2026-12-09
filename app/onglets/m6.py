"""Onglet M6 · Énergie des sites avec batteries (Membre 6).

Paramètres (dont une coupure d'électricité) → bouton Résoudre → statut, KPI, courbes
achat / batterie / consommation d'un site, coût marginal λ par site et créneau, carte des
sites colorés selon l'autonomie, tables et export. M6 lit la demande (M1) et les canaux (M2).
"""
from __future__ import annotations

import json

import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots
from streamlit_folium import st_folium

from app.components.cartes import cadrer, carte_tunis
from app.components.export import vers_excel
from app.components.graphiques import mise_en_forme
from app.components.kpi import afficher_kpis
from core.db import Database
from modules.m6_energie.model import M6Energie

VERT, ORANGE, ROUGE, BLEU, GRIS, VIOLET = "#2E7D32", "#F9A825", "#C62828", "#1565C0", "#9E9E9E", "#6A1B9A"

_N = st.column_config.NumberColumn
COLONNES = {
    "site_id": "Site", "h": "Créneau", "libelle": "Horaire",
    "conso_kwh": _N("Consommation (kWh)", format="%.2f"), "achat_kwh": _N("Achat (kWh)", format="%.2f"),
    "charge_kwh": _N("Charge (kWh)", format="%.2f"), "decharge_kwh": _N("Décharge (kWh)", format="%.2f"),
    "stock_kwh": _N("Stock fin de créneau (kWh)", format="%.2f"),
    "non_fourni_kwh": _N("Non fourni (kWh)", format="%.2f"),
    "lambda": _N("λ (DT/kWh)", format="%.3f"), "duale_batt": _N("Valeur kWh batterie (DT)", format="%.3f"),
    "coupure": st.column_config.CheckboxColumn("Coupure"),
}


def _scenarios_possibles(db: Database) -> list[str]:
    return sorted(db.lire("demande").scenario_id.unique())


def _derniers_runs(db: Database, scenario: str) -> tuple[pd.Series | None, pd.Series | None]:
    runs = db.lire("runs", scenario)
    runs = runs[runs.module == "M6"].sort_values("run_id")
    ok = runs[runs.statut.isin(["optimal", "limite_temps_solution"])]
    return (None if runs.empty else runs.iloc[-1]), (None if ok.empty else ok.iloc[-1])


def _module(db: Database, scenario: str, params: dict) -> M6Energie | None:
    """Module chargé (sans résolution) : consommation, délégations, autonomie pour l'affichage."""
    m = M6Energie(db, scenario, params)
    try:
        m.charger_entrees()
    except ValueError as e:
        st.warning(str(e))
        return None
    return m


# ---------------------------------------------------------------------- formulaire
def _formulaire(db: Database) -> None:
    p = db.parametres()
    scenarios = _scenarios_possibles(db)
    if not scenarios:
        st.warning("M6 a besoin des sites ouverts et des canaux : résoudre d'abord M1 puis M2.")
        return
    c1, c2, c3 = st.columns(3)
    scenario = c1.selectbox("Scénario (sites de M1, canaux de M2)", scenarios, key="m6_scenario",
                            index=scenarios.index("S0") if "S0" in scenarios else 0)
    params = {"gmax_kw": c1.number_input("Puissance souscrite par site (kW)", 1.0, 50.0, float(p["gmax_kw"]), 1.0,
                                         key="m6_gmax"),
              "penalite_energie": c2.number_input("Pénalité par kWh non fourni (DT)", 1.0, 1000.0,
                                                  float(p["penalite_energie"]), 10.0, key="m6_M")}
    rend = c2.slider("Rendement de la batterie (charge et décharge)", 0.70, 1.00,
                     float(p["rendement_charge"]), 0.01, key="m6_rend")
    params |= {"rendement_charge": rend, "rendement_decharge": rend}

    base = _module(db, scenario, {})
    if base is None:
        return
    with c3:
        coupure = st.toggle("Coupure d'électricité (scénario D3)", key="m6_coupure")
        if coupure:
            delegs = sorted(set(base.delegation.values()))
            choix = st.multiselect("Délégations coupées", delegs, default=delegs[:1], key="m6_delegs",
                                   help="Délégation d'un site : celle de la majorité des abonnés qu'il sert.")
            creneaux = st.multiselect("Créneaux coupés", base.H, default=base._pire_fenetre(), key="m6_creneaux",
                                      format_func=lambda h: base.libelle[h],
                                      help="Par défaut : les 8 h de plus forte consommation.")
            if choix and creneaux:
                params["coupure_electrique"] = {"delegation": choix, "creneaux": creneaux,
                                                "duree_h": sum(base.tau[h] for h in creneaux)}

    if st.button("Résoudre M6", type="primary", key="m6_go"):
        with st.spinner("Résolution Gurobi…"):
            r = M6Energie(db, scenario, params).executer()
        st.session_state.setdefault("m6_params", {})[scenario] = params
        if r.ok:
            st.toast(f"M6 · {scenario} résolu en {r.temps_s:.2f} s")


# ---------------------------------------------------------------------- graphiques
def _courbes(sol: pd.DataFrame, m: M6Energie, site: str) -> go.Figure:
    s = sol[sol.site_id == site].sort_values("h")
    x = [m.libelle[h] for h in s.h]
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=x, y=s.achat_kwh, name="Achat au réseau", marker_color=BLEU), secondary_y=False)
    fig.add_trace(go.Bar(x=x, y=s.decharge_kwh, name="Décharge batterie", marker_color=VERT), secondary_y=False)
    fig.add_trace(go.Bar(x=x, y=-s.charge_kwh, name="Charge batterie", marker_color="#81C784"), secondary_y=False)
    fig.add_trace(go.Bar(x=x, y=s.non_fourni_kwh, name="Non fourni", marker_color=ROUGE), secondary_y=False)
    fig.add_trace(go.Scatter(x=x, y=[m.cons[site, h] for h in s.h], name="Consommation", mode="lines+markers",
                             line=dict(color="black", dash="dash")), secondary_y=False)
    fig.add_trace(go.Scatter(x=x, y=s.stock_kwh, name="Stock batterie", mode="lines+markers",
                             line=dict(color=VIOLET, width=3)), secondary_y=True)
    fig.add_hline(y=float(m.e.reserve_kwh[site]), line_dash="dot", line_color=VIOLET, secondary_y=True,
                  annotation_text="réserve", annotation_position="bottom right")
    for h in m.creneaux_coupes if site in m.sites_coupes else []:
        fig.add_vrect(x0=m.H.index(h) - 0.5, x1=m.H.index(h) + 0.5, fillcolor=ROUGE, opacity=0.08, line_width=0)
    fig.update_layout(barmode="relative", legend=dict(orientation="h", y=-0.2), height=430)
    fig.update_yaxes(title_text="Énergie par créneau (kWh)", secondary_y=False)
    fig.update_yaxes(title_text="Stock (kWh)", secondary_y=True, rangemode="tozero")
    return mise_en_forme(fig, f"Site {site} : approvisionnement sur la journée")


def _carte_lambda(sol: pd.DataFrame, m: M6Energie) -> go.Figure:
    z = sol.pivot(index="site_id", columns="h", values="lambda").reindex(columns=m.H)
    fig = go.Figure(go.Heatmap(z=z.values, x=[m.libelle[h] for h in m.H], y=list(z.index), colorscale="YlOrRd",
                               zmin=0, colorbar=dict(title="DT/kWh"),
                               hovertemplate="%{y} · %{x} : λ = %{z:.3f} DT/kWh<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(height=max(320, 24 * len(z) + 120))
    return mise_en_forme(fig, "Coût marginal de l'énergie λ (duale du bilan)")


def _couleur_autonomie(h: float) -> str:
    return ROUGE if h < 4 else ORANGE if h < 8 else VERT


def _carte(db: Database, m: M6Energie, sol: pd.DataFrame) -> folium.Map:
    cand = db.lire("sites_candidats").set_index("site_id").loc[m.I]
    auto = m.autonomie_h()
    nf = sol.groupby("site_id").non_fourni_kwh.sum()
    carte = carte_tunis(zoom=11)
    for i, s in cand.iterrows():
        coupe = i in m.sites_coupes
        folium.CircleMarker(
            (s.lat, s.lon), radius=9, color="black" if coupe else "white", weight=3 if coupe else 1, fill=True,
            fill_color=_couleur_autonomie(auto[i]), fill_opacity=1,
            tooltip=(f"<b>{i}</b> · {m.delegation[i]}{' · COUPURE' if coupe else ''}<br>"
                     f"autonomie au pic {auto[i]:.1f} h · batterie {m.e.batt_max_kwh[i]:.1f} kWh<br>"
                     f"non fourni {nf.get(i, 0):.1f} kWh")).add_to(carte)
    return cadrer(carte, cand.lat, cand.lon)


# ---------------------------------------------------------------------- affichage
def _resultats(db: Database, scenario: str) -> None:
    dernier, ok = _derniers_runs(db, scenario)
    if dernier is None:
        st.info(f"Aucun run M6 pour le scénario « {scenario} ».")
        return
    if dernier.statut == "optimal":
        st.success(f"Scénario {scenario} : solution optimale en {dernier.temps_s:.2f} s.")
    else:
        st.error(dernier.message or dernier.statut)
    sol = db.lire("out_m6", scenario)
    if ok is None or sol.empty:
        return
    if dernier.statut != "optimal":
        st.caption("Ci-dessous : la dernière solution valide de ce scénario.")
    m = _module(db, scenario, st.session_state.get("m6_params", {}).get(scenario, {}))
    if m is None or set(sol.site_id) != set(m.I):
        st.warning("Les sites ont changé depuis la dernière résolution de M6 : relancer M6.")
        return

    afficher_kpis(json.loads(ok.kpi_json), par_ligne=4)
    st.caption("λ : coût d'un kWh de plus consommé par le site à ce créneau (le tarif en temps normal, la "
               "pénalité de non-fourniture quand la batterie est vide pendant une coupure). Valeur d'un kWh de "
               "batterie : économie permise par un kWh de capacité en plus. Autonomie : heures sur batterie "
               "pleine au pic de consommation.")

    gauche, droite = st.columns([3, 2])
    with gauche:
        defaut = m.sites_coupes[0] if m.sites_coupes else m.I[0]
        site = st.selectbox("Site", m.I, index=m.I.index(defaut), key=f"m6_site_{scenario}")
        st.plotly_chart(_courbes(sol, m, site), use_container_width=True)
    with droite:
        st_folium(_carte(db, m, sol), height=430, use_container_width=True, returned_objects=[],
                  key=f"m6_carte_{scenario}")
        st.caption("Autonomie au pic : rouge < 4 h, orange < 8 h, vert au-delà. Contour noir : site coupé.")
    st.plotly_chart(_carte_lambda(sol, m), use_container_width=True)

    tab = sol.drop(columns="scenario_id").assign(
        libelle=sol.h.map(m.libelle), conso_kwh=[m.cons[i, h] for i, h in zip(sol.site_id, sol.h)],
        coupure=[m.dispo[i, h] == 0 for i, h in zip(sol.site_id, sol.h)])
    tab = tab[["site_id", "h", "libelle", "conso_kwh", "achat_kwh", "charge_kwh", "decharge_kwh", "stock_kwh",
               "non_fourni_kwh", "lambda", "duale_batt", "coupure"]]
    with st.expander("Table de résultats"):
        st.dataframe(tab, use_container_width=True, hide_index=True, column_config=COLONNES)
    st.download_button("Exporter en Excel", key=f"m6_export_{scenario}", data=vers_excel({"energie": tab}),
                       file_name=f"M6_{scenario}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def afficher(db: Database) -> None:
    _formulaire(db)
    st.divider()
    scenario = st.session_state.get("m6_scenario")
    if scenario:
        _resultats(db, scenario)
