"""Onglet M5 · Routage multiflot avec QoS et revenu (Membre 5).

Paramètres → bouton Résoudre → statut, KPI, carte de charge des liens par créneau (π en
infobulle), trafic servi et écrêté par créneau, duales radio ν et latence μ par station,
tables et export. M5 lit M1 (demande), M2 (radio), M3 (réseau) et M4 (secours) du scénario.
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
from modules.m5_routage.model import M5Routage

ROUGE, BLEU, VERT, GRIS, NOIR, ORANGE = "#C62828", "#1565C0", "#2E7D32", "#9E9E9E", "#212121", "#EF6C00"
STYLE_NOEUD = {"coeur": (ROUGE, 11, "Cœur"), "agregation": (BLEU, 9, "Agrégation"),
               "passerelle": (VERT, 9, "Passerelle")}

_N = st.column_config.NumberColumn
COLONNES = {
    "link_id": "Lien", "site_id": "Station", "classe": "Classe", "h": "Créneau",
    "flux_mbps": _N("Flux (Mbps)", format="%.1f"), "taux_charge": _N("Charge", format="percent"),
    "capa_residuelle": _N("Capacité libre (Mbps)", format="%.1f"),
    "servi_mbps": _N("Servi (Mbps)", format="%.1f"), "ecrete_mbps": _N("Écrêté (Mbps)", format="%.1f"),
    "pi": _N("π (DT/Mbps)", format="%.4f"), "nu": _N("ν (DT/Mbps)", format="%.4f"),
    "mu": _N("μ", format="%.2f"),
    "sa_rhs_low": _N("Plage bas", format="%.1f"), "sa_rhs_up": _N("Plage haut", format="%.1f"),
}


def _couleur_charge(t: float) -> str:
    return ROUGE if t >= 0.999 else ORANGE if t >= 0.8 else VERT if t > 1e-6 else GRIS


def _scenarios(db: Database) -> list[str]:
    avec_m3 = set(db.lire("out_m3").scenario_id)
    pannes = db.lire("scenarios")
    pannes = set(pannes[pannes.type == "panne"].scenario_id)
    return sorted(set(db.lire("demande").scenario_id) & (avec_m3 | pannes))


def _derniers_runs(db: Database, scenario: str) -> tuple[pd.Series | None, pd.Series | None]:
    runs = db.lire("runs", scenario)
    runs = runs[runs.module == "M5"].sort_values("run_id")
    ok = runs[runs.statut.isin(["optimal", "limite_temps_solution"])]
    return (None if runs.empty else runs.iloc[-1]), (None if ok.empty else ok.iloc[-1])


def _base(db: Database, scenario: str) -> str | None:
    sc = db.lire("scenarios")
    ligne = sc[sc.scenario_id == scenario]
    return None if ligne.empty or pd.isna(ligne.base_scenario_id.iloc[0]) else ligne.base_scenario_id.iloc[0]


def _coupes_du_scenario(db: Database, scenario: str) -> list[str]:
    """Fibre coupée enregistrée pour un scénario de panne D2 (table `scenarios`)."""
    sc = db.lire("scenarios")
    ligne = sc[sc.scenario_id == scenario]
    if ligne.empty or not ligne.modifs_json.iloc[0]:
        return []
    return [m["coupure_lien"] for m in json.loads(ligne.modifs_json.iloc[0]) if m.get("coupure_lien")]


# ---------------------------------------------------------------------- formulaire
def _formulaire(db: Database) -> None:
    p = db.parametres()
    scenarios = _scenarios(db)
    if not scenarios:
        st.warning("M5 achemine le trafic sur le réseau construit : résoudre d'abord M1, M2 et M3 "
                   "(et M4 pour les secours).")
        return

    c1, c2, c3 = st.columns(3)
    scenario = c1.selectbox("Scénario", scenarios, key="m5_scenario",
                            index=scenarios.index("S0") if "S0" in scenarios else 0)
    base = _base(db, scenario)
    out3 = db.lire("out_m3", scenario)
    if out3.empty and base:
        out3 = db.lire("out_m3", base)
    phases = sorted(int(t) for t in out3.t.unique()) or [1]
    per = db.lire("periodes").set_index("t")
    phase = c1.radio("Demande routée", phases, index=len(phases) - 1, horizontal=True, key="m5_phase",
                     format_func=lambda t: f"Phase {t} (×{per.croissance.get(t, 1.0):g})")
    cl = db.lire("classes_trafic").set_index("classe")
    lmax = c2.number_input("Latence maximale du critique (ms)", 0.05, 5.0,
                           float(cl.latence_max_ms.get("crit")), 0.01, key="m5_lmax", format="%.3f")
    penalite = c2.number_input("Pénalité par Mbps critique écrêté (DT)", 0.0, 100_000.0,
                               float(p["penalite_critique"]), 10.0, key="m5_penalite")
    actifs = sorted(out3[(out3.t == out3.t.max()) & (out3.actif == 1)].link_id) if not out3.empty else []
    defaut = [l for l in _coupes_du_scenario(db, scenario) if l in actifs]
    coupes = c3.multiselect("Fibres coupées", actifs, default=defaut, key=f"m5_coupes_{scenario}",
                            help="Liens retirés du réseau pour ce calcul (comme le scénario D2).")

    if st.button("Résoudre M5", type="primary", key="m5_go"):
        params = {"phase": phase, "latence_max_ms": lmax, "penalite_critique": penalite}
        if coupes:
            params["liens_coupes"] = coupes
        if base:
            params["base_scenario_id"] = base
        with st.spinner("Résolution Gurobi…"):
            r = M5Routage(db, scenario, params).executer()
        if r.ok:
            st.toast(f"M5 · {scenario} résolu en {r.temps_s:.2f} s")


# ---------------------------------------------------------------------- graphiques
def _carte(noeuds: pd.DataFrame, sites: pd.DataFrame, liens: pd.DataFrame) -> folium.Map:
    m = carte_tunis(zoom=11)
    pos = pd.concat([noeuds[["lat", "lon"]], sites[["lat", "lon"]]])
    for _, l in liens.iterrows():
        if not (l.u in pos.index and l.v in pos.index):
            continue
        pts = [(pos.lat[l.u], pos.lon[l.u]), (pos.lat[l.v], pos.lon[l.v])]
        folium.PolyLine(pts, color=_couleur_charge(l.taux_charge), weight=3 + 7 * min(l.taux_charge, 1.0),
                        opacity=0.9,
                        tooltip=f"<b>{l.link_id}</b> {l.u} – {l.v}<br>flux {l.flux_mbps:,.0f} Mbps · charge "
                                f"{100 * l.taux_charge:.0f} %<br>π = {l.pi:.4f} DT/Mbps".replace(",", " ")
                        ).add_to(m)
    for sid, s in sites.iterrows():
        couleur = ROUGE if s.ecrete_mbps > 1e-3 else VERT
        folium.CircleMarker((s.lat, s.lon), radius=6, color="white", weight=1, fill=True, fill_color=couleur,
                            fill_opacity=1,
                            tooltip=f"<b>{sid}</b> · servi {s.servi_mbps:,.0f} Mbps · écrêté {s.ecrete_mbps:,.0f} "
                                    f"Mbps<br>ν = {s.nu:.4f}".replace(",", " ")).add_to(m)
    for nid, n in noeuds.iterrows():
        couleur, rayon, libelle = STYLE_NOEUD.get(n.type, (BLEU, 9, n.type))
        folium.CircleMarker((n.lat, n.lon), radius=rayon, color="white", weight=2, fill=True, fill_color=couleur,
                            fill_opacity=1, tooltip=f"<b>{nid}</b> · {libelle}").add_to(m)
    return cadrer(m, pos.lat, pos.lon)


def _graphe_creneaux(sites: pd.DataFrame, libelles: dict[int, str]) -> go.Figure:
    g = sites.groupby(["h", "classe"])[["servi_mbps", "ecrete_mbps"]].sum().reset_index()
    fig = go.Figure()
    for classe, (c_servi, c_ecr) in {"crit": (BLEU, ROUGE), "be": (VERT, ORANGE)}.items():
        d = g[g.classe == classe]
        x = [libelles.get(h, h) for h in d.h]
        fig.add_trace(go.Bar(x=x, y=d.servi_mbps, name=f"{classe} servi", marker_color=c_servi))
        fig.add_trace(go.Bar(x=x, y=d.ecrete_mbps, name=f"{classe} écrêté", marker_color=c_ecr))
    fig.update_layout(barmode="stack", legend=dict(orientation="h", y=-0.25))
    fig.update_yaxes(title="Mbps")
    return mise_en_forme(fig, "Trafic servi et écrêté par créneau")


def _graphe_nu(sites: pd.DataFrame, libelles: dict[int, str]) -> go.Figure | None:
    nu = sites[sites.classe == "crit"].pivot_table(index="site_id", columns="h", values="nu")
    if (nu.abs() < 1e-9).all().all():
        return None
    fig = go.Figure(go.Heatmap(z=nu.values, x=[libelles.get(h, h) for h in nu.columns], y=nu.index,
                               colorscale="Oranges", colorbar=dict(title="ν"),
                               hovertemplate="%{y}, %{x} : ν = %{z:.3f} DT/Mbps<extra></extra>"))
    return mise_en_forme(fig, "Valeur d'un Mbps radio en plus (ν)")


# ---------------------------------------------------------------------- affichage
def _resultats(db: Database, scenario: str) -> None:
    dernier, ok = _derniers_runs(db, scenario)
    if dernier is None:
        st.info(f"Aucun run M5 pour le scénario « {scenario} ».")
        return
    if dernier.statut == "optimal":
        st.success(f"Scénario {scenario} : solution optimale en {dernier.temps_s:.2f} s.")
    elif dernier.statut == "limite_temps_solution":
        st.warning(f"Scénario {scenario} : {dernier.message}")
    else:
        st.error(dernier.message or dernier.statut)
    out = db.lire("out_m5", scenario)
    if ok is None or out.empty:
        return
    if dernier.statut not in ("optimal", "limite_temps_solution"):
        st.caption("Ci-dessous : la dernière solution valide de ce scénario.")

    afficher_kpis(json.loads(ok.kpi_json), par_ligne=4)
    st.caption("Duales (PL) : π = revenu gagné par Mbps de fibre en plus sur un lien et un créneau ; ν = par Mbps "
               "radio en plus sur une station ; μ = par unité de « Mbps·ms » de latence tolérée en plus. Une duale "
               "nulle signifie que la ressource n'est pas limitante.")

    cr = db.lire("creneaux").set_index("h")
    libelles = cr.libelle.to_dict()
    liens = out[out.type == "lien"].join(db.lire("liens_candidats").set_index("link_id")[["u", "v"]], on="link_id")
    sites_out = out[out.type == "site"]
    noeuds = db.lire("noeuds_backbone").set_index("node_id")
    cand = db.lire("sites_candidats").set_index("site_id")

    gauche, droite = st.columns([3, 2])
    with gauche:
        H = sorted(int(h) for h in liens.h.unique())
        h = st.select_slider("Créneau affiché", H, value=H[-1], key=f"m5_h_{scenario}",
                             format_func=lambda x: libelles.get(x, x))
        par_site = sites_out[sites_out.h == h].groupby("site_id").agg(
            servi_mbps=("servi_mbps", "sum"), ecrete_mbps=("ecrete_mbps", "sum"), nu=("nu", "first"))
        st_folium(_carte(noeuds, cand.join(par_site, how="inner"), liens[liens.h == h]), height=560,
                  use_container_width=True, returned_objects=[], key=f"m5_carte_{scenario}_{h}")
        st.caption("Liens : vert = chargé, orange ≥ 80 %, rouge = saturé (π peut être > 0) ; épaisseur = charge. "
                   "Stations : rouge = une partie du trafic est écrêtée.")
    with droite:
        st.plotly_chart(_graphe_creneaux(sites_out, libelles), use_container_width=True)
        nu = _graphe_nu(sites_out, libelles)
        if nu is not None:
            st.plotly_chart(nu, use_container_width=True)

    crit = sites_out[(sites_out.classe == "crit") & (sites_out.mu.abs() > 1e-9)]
    if not crit.empty:
        st.warning("Latence limitante (μ > 0) pour : " + ", ".join(sorted(crit.site_id.unique()))
                   + ". Leur meilleur chemin dépasse la latence maximale : le trafic critique est écrêté.")

    tab_liens = liens[["link_id", "h", "flux_mbps", "taux_charge", "capa_residuelle", "pi", "sa_rhs_low",
                       "sa_rhs_up"]].sort_values(["h", "taux_charge"], ascending=[True, False])
    tab_sites = sites_out[["site_id", "classe", "h", "servi_mbps", "ecrete_mbps", "nu", "mu"]]
    with st.expander("Table de résultats"):
        st.dataframe(tab_liens, use_container_width=True, hide_index=True, column_config=COLONNES)
        st.dataframe(tab_sites, use_container_width=True, hide_index=True, column_config=COLONNES)
    st.download_button("Exporter en Excel", key=f"m5_export_{scenario}",
                       data=vers_excel({"liens": tab_liens, "stations": tab_sites,
                                        "out_m5": out.drop(columns="scenario_id")}),
                       file_name=f"M5_{scenario}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def afficher(db: Database) -> None:
    _formulaire(db)
    st.divider()
    scenario = st.session_state.get("m5_scenario")
    if scenario:
        _resultats(db, scenario)
