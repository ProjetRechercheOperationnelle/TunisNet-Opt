"""Onglet M7 · Tournée de maintenance (Membre 7).

Paramètres → bouton Résoudre → statut, KPI, carte de la tournée numérotée (sites reportés
en gris), planning de la journée, décomposition des priorités (M1, M4, M6), tables et export.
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
from modules.m7_maintenance.model import DEPOT, M7Maintenance

ROUGE, ORANGE, BLEU, VERT, GRIS, VIOLET, NOIR = "#C62828", "#EF6C00", "#1565C0", "#2E7D32", "#9E9E9E", "#6A1B9A", "#212121"

_N = st.column_config.NumberColumn
COLONNES = {
    "ordre": _N("Ordre", format="%d"), "site_id": "Site", "arrivee": "Arrivée",
    "priorite": _N("Priorité", format="%.2f"), "priorite_base": _N("Priorité de base", format="%.0f"),
    "abonnes": _N("Abonnés (M1)", format="localized"),
    "non_protegeable": st.column_config.CheckboxColumn("Non protégeable (M4)"),
    "stress_batterie": _N("Stress batterie (M6)", format="%.2f"),
    "en_alarme": st.column_config.CheckboxColumn("En alarme"),
    "en_panne": st.column_config.CheckboxColumn("En panne"),
    "obligatoire": st.column_config.CheckboxColumn("Obligatoire"),
    "duree_h": _N("Intervention (h)", format="%.1f"),
    "statut": "Statut",
}


def _heure(h: float) -> str:
    m = int(round(h * 60))
    return f"{m // 60:02d}h{m % 60:02d}"


def _scenarios(db: Database) -> list[str]:
    return sorted(db.lire("out_m1").scenario_id.unique())


def _base(db: Database, scenario: str) -> str | None:
    """Réseau de référence d'un scénario de panne (table `scenarios`), sinon None."""
    sc = db.lire("scenarios")
    ligne = sc[sc.scenario_id == scenario]
    return None if ligne.empty or pd.isna(ligne.base_scenario_id.iloc[0]) else ligne.base_scenario_id.iloc[0]


def _derniers_runs(db: Database, scenario: str) -> tuple[pd.Series | None, pd.Series | None]:
    runs = db.lire("runs", scenario)
    runs = runs[runs.module == "M7"].sort_values("run_id")
    ok = runs[runs.statut.isin(["optimal", "limite_temps_solution"])]
    return (None if runs.empty else runs.iloc[-1]), (None if ok.empty else ok.iloc[-1])


# ---------------------------------------------------------------------- formulaire
def _formulaire(db: Database) -> None:
    p = db.parametres()
    scenarios = _scenarios(db)
    if not scenarios:
        st.warning("M7 a besoin des sites ouverts : résoudre d'abord M1 (et M6 pour le stress batterie).")
        return
    c1, c2, c3 = st.columns(3)
    scenario = c1.selectbox("Scénario", scenarios, key="m7_scenario",
                            index=scenarios.index("S0") if "S0" in scenarios else 0)
    params = {
        "tmax_h": c1.slider("Durée de travail Tmax (h)", 2.0, 12.0, float(p["tmax_h"]), 0.5, key="m7_tmax"),
        "nb_sites_tournee": c2.slider("Sites candidats à la tournée", 3, 20, int(p["nb_sites_tournee"]),
                                      key="m7_nb"),
        "vitesse_kmh": c2.number_input("Vitesse moyenne (km/h)", 5.0, 80.0, float(p["vitesse_kmh"]), 5.0,
                                       key="m7_vitesse"),
        "a1_abonnes": c3.number_input("a1 : poids des abonnés (par millier)", 0.0, 10.0, float(p["a1_abonnes"]),
                                      0.5, key="m7_a1"),
        "a2_non_protegeable": c3.number_input("a2 : bonus site non protégeable (M4)", 0.0, 20.0,
                                              float(p["a2_non_protegeable"]), 0.5, key="m7_a2"),
        "a3_energie": c3.number_input("a3 : poids du stress batterie (M6)", 0.0, 20.0, float(p["a3_energie"]), 0.5,
                                      key="m7_a3"),
    }
    base = _base(db, scenario)
    if base:
        params["base_scenario_id"] = base
        c1.caption(f"Scénario de panne : les sites ouverts dans {base} et fermés ici sont en panne (obligatoires).")

    if st.button("Résoudre M7", type="primary", key="m7_go"):
        with st.spinner("Résolution Gurobi…"):
            r = M7Maintenance(db, scenario, params).executer()
        st.session_state.setdefault("m7_params", {})[scenario] = params
        if r.ok:
            st.toast(f"M7 · {scenario} résolu en {r.temps_s:.2f} s")


# ---------------------------------------------------------------------- graphiques
def _carte(m: M7Maintenance, sol: pd.DataFrame) -> folium.Map:
    carte = carte_tunis(zoom=11)
    visites = sol[sol.reporte == 0].sort_values("ordre")
    boucle = [DEPOT] + list(visites.site_id) + [DEPOT]
    if len(boucle) > 2:
        folium.PolyLine([m.coords[i] for i in boucle], color=BLEU, weight=4, opacity=0.8).add_to(carte)
    pos = m.detail
    for i in pos.index:
        if i not in m.coords:  # hors des candidats de la tournée
            continue
        lat, lon = m.coords[i]
        info = (f"<b>{i}</b> · priorité {pos.priorite[i]:.2f} · intervention {pos.duree_h[i]:.1f} h"
                f"{' · EN ALARME' if pos.en_alarme[i] else ''}{' · EN PANNE' if pos.en_panne[i] else ''}")
        ligne = visites[visites.site_id == i]
        if len(ligne):
            k = int(ligne.ordre.iloc[0])
            couleur = ROUGE if pos.obligatoire[i] else BLEU
            folium.Marker((lat, lon), tooltip=f"{info}<br>arrivée {_heure(ligne.heure_arrivee.iloc[0])}",
                          icon=folium.DivIcon(html=f'<div style="background:{couleur};color:white;border-radius:50%;'
                                                   f'width:24px;height:24px;text-align:center;line-height:24px;'
                                                   f'font-weight:bold;border:2px solid white">{k}</div>',
                                              icon_size=(24, 24), icon_anchor=(12, 12))).add_to(carte)
        else:
            folium.CircleMarker((lat, lon), radius=7, color=ROUGE if pos.obligatoire[i] else "white", weight=2,
                                fill=True, fill_color=GRIS, fill_opacity=1, tooltip=f"{info}<br>reporté").add_to(carte)
    folium.Marker(m.coords[DEPOT], tooltip="Dépôt", icon=folium.Icon(color="black", icon="home")).add_to(carte)
    lats = [c[0] for c in m.coords.values()]
    lons = [c[1] for c in m.coords.values()]
    return cadrer(carte, lats, lons)


def _planning(m: M7Maintenance, sol: pd.DataFrame) -> go.Figure:
    visites = sol[sol.reporte == 0].sort_values("ordre")
    fig = go.Figure()
    prec, t = DEPOT, m.heure_depart
    etapes = list(visites.site_id) + [DEPOT]
    for i in etapes:
        trajet = m.t[prec, i] if prec != i else 0.0
        fig.add_trace(go.Bar(y=["Journée"], x=[trajet], base=[t], orientation="h", marker_color=GRIS,
                             showlegend=False, hovertemplate=f"trajet {prec} → {i} : {trajet * 60:.0f} min<extra></extra>"))
        t += trajet
        if i != DEPOT:
            d = float(m.detail.duree_h[i])
            fig.add_trace(go.Bar(y=["Journée"], x=[d], base=[t], orientation="h", text=[i], textposition="inside",
                                 marker_color=ROUGE if m.detail.obligatoire[i] else BLEU, showlegend=False,
                                 hovertemplate=f"{i} : {_heure(t)} – {_heure(t + d)}<extra></extra>"))
            t += d
        prec = i
    fin = m.heure_depart + float(m.p["tmax_h"])
    fig.add_vline(x=fin, line_dash="dash", line_color=ROUGE, annotation_text=f"fin de journée {_heure(fin)}")
    ticks = list(range(int(m.heure_depart), int(fin) + 2))
    fig.update_xaxes(tickvals=ticks, ticktext=[f"{h:02d}h" for h in ticks], title="Heure")
    fig.update_layout(barmode="overlay", height=200, bargap=0.3)
    return mise_en_forme(fig, "Planning : trajets (gris), interventions (bleu, rouge si obligatoire)")


def _priorites(m: M7Maintenance) -> go.Figure:
    d = m.detail.sort_values("priorite", ascending=False)
    p = m.p
    parts = [("Priorité de base", d.priorite_base, GRIS),
             ("Abonnés (M1)", float(p["a1_abonnes"]) * d.abonnes / 1000, BLEU),
             ("Non protégeable (M4)", float(p["a2_non_protegeable"]) * d.non_protegeable, ORANGE),
             ("Stress batterie (M6)", float(p["a3_energie"]) * d.stress_batterie, VERT)]
    fig = go.Figure([go.Bar(x=d.index, y=v, name=n, marker_color=c, hovertemplate="%{x} : %{y:.2f}<extra></extra>")
                     for n, v, c in parts])
    fig.update_layout(barmode="stack", legend=dict(orientation="h", y=-0.25), height=380)
    fig.update_yaxes(title="Priorité p_i")
    return mise_en_forme(fig, "Décomposition des priorités")


# ---------------------------------------------------------------------- affichage
def _resultats(db: Database, scenario: str) -> None:
    dernier, ok = _derniers_runs(db, scenario)
    if dernier is None:
        st.info(f"Aucun run M7 pour le scénario « {scenario} ».")
        return
    if dernier.statut == "optimal":
        st.success(f"Scénario {scenario} : solution optimale en {dernier.temps_s:.2f} s.")
        if dernier.message:
            st.warning(dernier.message)
    elif dernier.statut == "limite_temps_solution":
        st.warning(f"Scénario {scenario} : {dernier.message}")
    else:
        st.error(dernier.message or dernier.statut)
    sol = db.lire("out_m7", scenario)
    if ok is None or sol.empty:
        return
    params = st.session_state.get("m7_params", {}).get(scenario, {})
    if not params and _base(db, scenario):
        params = {"base_scenario_id": _base(db, scenario)}
    m = M7Maintenance(db, scenario, params)
    try:
        m.charger_entrees()
    except ValueError as e:
        st.warning(str(e))
        return
    if set(sol.site_id) != set(m.detail.index):
        st.warning("Les données ont changé depuis la dernière résolution de M7 : relancer M7.")
        return

    afficher_kpis(json.loads(ok.kpi_json), par_ligne=4)
    st.caption("Priorité traitée : part de la priorité des sites candidats (V') visitée dans la journée. "
               "Sites reportés : sites candidats non visités, à reprendre le lendemain.")

    gauche, droite = st.columns([3, 2])
    with gauche:
        st_folium(_carte(m, sol), height=520, use_container_width=True, returned_objects=[],
                  key=f"m7_carte_{scenario}")
        st.caption("Numéros : ordre de visite (rouge = site obligatoire : en alarme ou en panne). "
                   "Gris : reporté (contour rouge s'il était obligatoire). Maison : dépôt.")
    with droite:
        st.plotly_chart(_priorites(m), use_container_width=True)
    st.plotly_chart(_planning(m, sol), use_container_width=True)

    tab = m.detail.join(sol.set_index("site_id")[["ordre", "heure_arrivee"]]).reset_index(names="site_id")
    tab["arrivee"] = tab.heure_arrivee.map(lambda h: _heure(h) if pd.notna(h) else "")
    tab["statut"] = ["visité" if pd.notna(o) else ("hors tournée" if i in m.hors_tournee else "reporté")
                     for i, o in zip(tab.site_id, tab.ordre)]
    tab = tab.sort_values(["ordre", "priorite"], ascending=[True, False])[
        ["ordre", "site_id", "arrivee", "statut", "priorite", "priorite_base", "abonnes", "non_protegeable",
         "stress_batterie", "en_alarme", "en_panne", "obligatoire", "duree_h"]]
    for c in ("non_protegeable", "en_alarme", "en_panne", "obligatoire"):
        tab[c] = tab[c].astype(bool)
    with st.expander("Table de résultats"):
        st.dataframe(tab, use_container_width=True, hide_index=True, column_config=COLONNES)
    st.download_button("Exporter en Excel", key=f"m7_export_{scenario}", data=vers_excel({"tournee": tab}),
                       file_name=f"M7_{scenario}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def afficher(db: Database) -> None:
    _formulaire(db)
    st.divider()
    scenario = st.session_state.get("m7_scenario")
    if scenario:
        _resultats(db, scenario)
