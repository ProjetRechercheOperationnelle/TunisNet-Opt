"""Page 5 · Valeurs duales de M5 (π, ν, μ) et M6 (λ) et recommandations (Membre 5).

- M5 : carte des liens colorés par π et des stations par ν, stations bloquées par la latence (μ),
  tableau des ressources à renforcer en priorité ;
- M6 : λ (valeur d'un kWh) par site et créneau, valeur d'un kWh de batterie en plus ;
- Rétroaction M5 -> M3 : lancement et historique des itérations.

Seules les duales « utiles » (core.duales.duales_utiles) sont comptées comme limitantes : une duale
dégénérée, sur une contrainte juste saturée, ne rapporte rien si l'on ajoute de la capacité.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import folium  # noqa: E402
import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402
from streamlit_folium import st_folium  # noqa: E402

from app.components import ui  # noqa: E402
from app.components.cartes import cadrer, carte_tunis  # noqa: E402
from app.components.export import vers_excel  # noqa: E402
from app.components.graphiques import mise_en_forme  # noqa: E402
from core.config import settings  # noqa: E402
from core.db import init_db  # noqa: E402
from core.duales import duales_utiles  # noqa: E402
from core.pipeline import retroaction_m5_m3  # noqa: E402

ui.configurer_page("Valeurs duales", ":material/insights:")
ui.entete("Valeurs duales", "Le gain de l'objectif pour une unité de ressource en plus : quelle ressource "
          "limite vraiment le réseau, et combien vaudrait de la renforcer. Disponible pour les PL : M5 "
          "(routage) et M6 (énergie).", surtitre="Analyse")
db = init_db()

ROUGE, BLEU, VERT, GRIS, ORANGE, VIOLET = "#C62828", "#1565C0", "#2E7D32", "#9E9E9E", "#EF6C00", "#6A1B9A"
_N = st.column_config.NumberColumn

scenarios = sorted(set(db.lire("out_m5").scenario_id) | set(db.lire("out_m6").scenario_id))
if not scenarios:
    st.info("Aucune valeur duale : résoudre M5 ou M6 (page Modules), ou lancer un scénario (page Scénarios).")
    st.stop()
reference = settings()["scenario_reference"]
scenario = st.selectbox("Scénario", scenarios, index=scenarios.index(reference) if reference in scenarios else 0)
libelles = db.lire("creneaux").set_index("h").libelle.to_dict()

onglet_m5, onglet_m6, onglet_retro = st.tabs(["Fibre, radio et latence (M5)", "Énergie (M6)",
                                              "Rétroaction M5 → M3"])


# ---------------------------------------------------------------------- M5
def _recommandations_m5(liens: pd.DataFrame, sites: pd.DataFrame, m2: pd.DataFrame) -> pd.DataFrame:
    lignes = []
    utiles = duales_utiles(liens, liens.flux_mbps + liens.capa_residuelle)
    for l, g in utiles.groupby("link_id"):
        lignes.append({"Ressource": "Fibre", "Élément": l, "Duale": "π",
                       "Valeur (DT/jour)": 1000 * g.pi.sum(), "Unité": "par Gbps en plus",
                       "Créneaux limitants": ", ".join(libelles.get(h, str(h)) for h in sorted(g.h)),
                       "Recommandation": "ajouter de la capacité sur ce lien (rétroaction M5 → M3)"})
    tot = sites.groupby(["site_id", "h"]).agg(servi=("servi_mbps", "sum"), ecrete=("ecrete_mbps", "sum"),
                                              nu=("nu", "first"), sa_rhs_up=("sa_rhs_up", "first")).reset_index()
    tot = tot.join(m2.set_index("site_id")[["nb_canaux", "capa_radio_mbps"]], on="site_id")
    second_membre = tot.capa_radio_mbps - tot.servi - tot.ecrete  # Gurobi : -Σ v <= Rad - Σ d
    tot = duales_utiles(tot.rename(columns={"nu": "pi"}), second_membre).rename(columns={"pi": "nu"})
    canal = (m2.capa_radio_mbps / m2.nb_canaux.clip(lower=1)).median() if not m2.empty else 0.0
    for i, g in tot.groupby("site_id"):
        gain = float((g.nu * g.ecrete.clip(upper=canal)).sum())
        if gain < 0.01:  # bruit numérique : rien n'est vraiment écrêté
            continue
        lignes.append({"Ressource": "Radio", "Élément": i, "Duale": "ν",
                       "Valeur (DT/jour)": gain, "Unité": f"pour un canal de plus (≈ {canal:.0f} Mbps)",
                       "Créneaux limitants": ", ".join(libelles.get(h, str(h)) for h in sorted(g.h)),
                       "Recommandation": "activer un canal de plus dans M2"})
    lat = sites[(sites.classe == "crit") & (sites.mu.abs() > 1e-9)]
    for i, g in lat.groupby("site_id"):
        lignes.append({"Ressource": "Latence", "Élément": i, "Duale": "μ",
                       "Valeur (DT/jour)": float(g.ecrete_mbps.sum()), "Unité": "Mbps critiques bloqués",
                       "Créneaux limitants": ", ".join(libelles.get(h, str(h)) for h in sorted(g.h)),
                       "Recommandation": "raccourcir son chemin vers le cœur (lien plus direct dans M3)"})
    return pd.DataFrame(lignes)


def _carte_m5(liens: pd.DataFrame, sites: pd.DataFrame) -> folium.Map:
    cand = db.lire("liens_candidats").set_index("link_id")
    noeuds = db.lire("noeuds_backbone").set_index("node_id")
    pos_sites = db.lire("sites_candidats").set_index("site_id")
    utiles = duales_utiles(liens, liens.flux_mbps + liens.capa_residuelle)
    pi = utiles.groupby("link_id").pi.sum()
    m2 = db.lire("out_m2", scenario)
    tot = sites.groupby(["site_id", "h"]).agg(nu=("nu", "first"), sa_rhs_up=("sa_rhs_up", "first"),
                                              dem=("servi_mbps", "sum"), ecr=("ecrete_mbps", "sum")).reset_index()
    radio = m2[m2.type == "site"].set_index("site_id").capa_radio_mbps
    second_membre = tot.site_id.map(radio).fillna(0.0) - tot.dem - tot.ecr  # Gurobi : -Σ v <= Rad - Σ d
    nu_ok = duales_utiles(tot.rename(columns={"nu": "pi"}), second_membre)
    nu = nu_ok.groupby("site_id").pi.sum()
    bloques = set(sites[(sites.classe == "crit") & (sites.mu.abs() > 1e-9)].site_id)

    m = carte_tunis(zoom=11)
    ids = set(sites.site_id)
    pos = pd.concat([noeuds[["lat", "lon"]], pos_sites.loc[pos_sites.index.isin(ids), ["lat", "lon"]]])
    pmax = max(float(pi.max()) if not pi.empty else 0.0, 1e-9)
    for l in liens.link_id.unique():
        u, v = cand.u[l], cand.v[l]
        if not (u in pos.index and v in pos.index):
            continue
        val = float(pi.get(l, 0.0))
        folium.PolyLine([(pos.lat[u], pos.lon[u]), (pos.lat[v], pos.lon[v])],
                        color=ROUGE if val > 0 else GRIS, weight=2 + 8 * val / pmax, opacity=0.85,
                        tooltip=f"<b>{l}</b> · Σπ = {val:.3f} DT/Mbps"
                                + (" (limitant)" if val > 0 else " (non limitant)")).add_to(m)
    nmax = max(float(nu.max()) if not nu.empty else 0.0, 1e-9)
    for i in sorted(ids):
        val = float(nu.get(i, 0.0))
        couleur = VIOLET if i in bloques else ORANGE if val > 0 else VERT
        etat = ("bloquée par la latence (μ > 0)" if i in bloques
                else f"radio limitante, Σν = {val:.3f} DT/Mbps" if val > 0 else "radio suffisante")
        folium.CircleMarker((pos_sites.lat[i], pos_sites.lon[i]), radius=5 + 6 * val / nmax, color="white",
                            weight=1, fill=True, fill_color=couleur, fill_opacity=1,
                            tooltip=f"<b>{i}</b> · {etat}").add_to(m)
    for nid, n in noeuds.iterrows():
        folium.CircleMarker((n.lat, n.lon), radius=9, color="white", weight=2, fill=True,
                            fill_color=ROUGE if n.type == "coeur" else BLEU, fill_opacity=1,
                            tooltip=f"<b>{nid}</b>").add_to(m)
    return cadrer(m, pos.lat, pos.lon)


with onglet_m5:
    out5 = db.lire("out_m5", scenario)
    if out5.empty:
        st.info(f"M5 n'a pas été résolu pour « {scenario} ».")
    else:
        liens, sites = out5[out5.type == "lien"], out5[out5.type == "site"]
        m2 = db.lire("out_m2", scenario)
        if m2.empty:
            base = db.lire("scenarios").set_index("scenario_id").base_scenario_id.get(scenario)
            m2 = db.lire("out_m2", base) if isinstance(base, str) else m2
        m2 = m2[m2.type == "site"]
        reco = _recommandations_m5(liens, sites, m2)
        c1, c2, c3 = st.columns(3)
        n = reco.Ressource.value_counts() if not reco.empty else pd.Series(dtype=int)
        c1.metric("Liens fibre limitants (π)", int(n.get("Fibre", 0)), help="π > 0 et non dégénérée")
        c2.metric("Stations limitées par la radio (ν)", int(n.get("Radio", 0)))
        c3.metric("Stations bloquées par la latence (μ)", int(n.get("Latence", 0)))

        gauche, droite = st.columns([3, 2])
        with gauche:
            st_folium(_carte_m5(liens, sites), height=520, use_container_width=True, returned_objects=[],
                      key=f"duales_carte_{scenario}")
            st.caption("Liens : rouge et épais = fibre limitante (Σ_h π). Stations : orange = radio limitante "
                       "(taille ∝ Σ_h ν), violet = trafic critique bloqué par la latence, vert = rien ne limite.")
        with droite:
            nu = sites[sites.classe == "crit"].pivot_table(index="site_id", columns="h", values="nu")
            if not nu.empty and (nu.abs() > 1e-9).any().any():
                fig = go.Figure(go.Heatmap(z=nu.values, x=[libelles.get(h, h) for h in nu.columns], y=nu.index,
                                           colorscale="Oranges", colorbar=dict(title="ν"),
                                           hovertemplate="%{y}, %{x} : ν = %{z:.3f}<extra></extra>"))
                st.plotly_chart(mise_en_forme(fig, "ν par station et créneau (DT par Mbps radio)"),
                                use_container_width=True)
            pis = liens.pivot_table(index="link_id", columns="h", values="pi")
            if not pis.empty and (pis.abs() > 1e-9).any().any():
                fig = go.Figure(go.Heatmap(z=pis.values, x=[libelles.get(h, h) for h in pis.columns], y=pis.index,
                                           colorscale="Reds", colorbar=dict(title="π")))
                st.plotly_chart(mise_en_forme(fig, "π par lien et créneau (DT par Mbps de fibre)"),
                                use_container_width=True)
            elif reco.empty or "Fibre" not in set(reco.Ressource):
                st.success("Aucun lien fibre limitant : π = 0 partout (ou dégénérée). Renforcer la fibre ne "
                           "rapporterait rien ; la rétroaction M5 → M3 n'a rien à corriger.")

        st.subheader("À renforcer en priorité")
        if reco.empty:
            st.success("Aucune ressource limitante dans ce scénario.")
        else:
            reco = reco.sort_values(["Ressource", "Valeur (DT/jour)"], ascending=[True, False])
            st.dataframe(reco, hide_index=True, use_container_width=True,
                         column_config={"Valeur (DT/jour)": _N(format="%.1f")})
            st.caption("Fibre : revenu par jour d'un Gbps en plus (1000 · Σ_h π). Radio : revenu par jour d'un "
                       "canal de plus, borné par le trafic réellement écrêté (Σ_h ν · min(canal, écrêté)). "
                       "Latence : la valeur est le trafic critique bloqué (Mbps·créneau), car μ mesure un "
                       "assouplissement de la limite de latence, pas une capacité.")
        st.download_button("Exporter en Excel", key=f"duales_export_{scenario}",
                           data=vers_excel({"recommandations": reco, "liens": liens.drop(columns="scenario_id"),
                                            "stations": sites.drop(columns="scenario_id")}),
                           file_name=f"Duales_{scenario}.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ---------------------------------------------------------------------- M6
with onglet_m6:
    out6 = db.lire("out_m6", scenario)
    if out6.empty:
        st.info(f"M6 n'a pas été résolu pour « {scenario} ».")
    else:
        lam = out6.pivot_table(index="site_id", columns="h", values="lambda")
        moy = out6.groupby("h")["lambda"].mean()
        c1, c2 = st.columns(2)
        c1.metric("λ maximal", f"{out6['lambda'].max():.2f} DT/kWh",
                  help="Valeur d'un kWh fourni en plus, au pire site et au pire créneau.")
        c2.metric("Sites avec énergie non fournie", int((out6.groupby("site_id").non_fourni_kwh.sum() > 1e-6).sum()))
        gauche, droite = st.columns(2)
        with gauche:
            fig = go.Figure(go.Heatmap(z=lam.values, x=[libelles.get(h, h) for h in lam.columns], y=lam.index,
                                       colorscale="Blues", colorbar=dict(title="λ"),
                                       hovertemplate="%{y}, %{x} : λ = %{z:.3f} DT/kWh<extra></extra>"))
            st.plotly_chart(mise_en_forme(fig, "λ par site et créneau (DT par kWh)"), use_container_width=True)
        with droite:
            fig = go.Figure(go.Scatter(x=[libelles.get(h, h) for h in moy.index], y=moy.values, mode="lines+markers",
                                       line=dict(color=BLEU)))
            fig.update_yaxes(title="DT/kWh")
            st.plotly_chart(mise_en_forme(fig, "λ moyen par créneau"), use_container_width=True)
        batt = out6.groupby("site_id").duale_batt.sum().abs().sort_values(ascending=False)
        batt = batt[batt > 1e-9]
        st.subheader("Batteries à agrandir en priorité")
        if batt.empty:
            st.success("Aucune batterie n'est pleine au mauvais moment : un kWh de batterie en plus ne rapporterait rien.")
        else:
            st.dataframe(batt.rename("Valeur d'un kWh de batterie (DT/jour)").reset_index(), hide_index=True,
                         use_container_width=True)
        st.caption("λ est la duale du bilan d'énergie : le coût d'un kWh consommé en plus. Elle suit le tarif "
                   "aux heures normales et monte jusqu'à la pénalité pendant une coupure d'électricité, quand "
                   "la batterie ne suffit plus.")


# ---------------------------------------------------------------------- rétroaction
with onglet_retro:
    conf = settings()["retroaction"]
    st.markdown(
        "La rétroaction utilise les π de M5 pour corriger le coût de capacité de M3 : sur un lien limitant, "
        "un Gbps en plus rapporte **1000 · Σ_h π** DT par jour, soit **V = 1000 · jours · Σ_h π** sur l'horizon. "
        "Le coût devient **k − V** ; M3, M4 et M5 sont relancés, jusqu'à ce qu'aucun lien ne limite plus.")
    if db.lire("out_m3", scenario).empty:
        st.info("La rétroaction demande la chaîne complète (M3 résolu) : non disponible pour un scénario de panne.")
    else:
        c1, c2 = st.columns(2)
        iterations = c1.number_input("Itérations au plus", 1, 10, int(conf["iterations_max"]), key="retro_it")
        jours = c2.number_input("Horizon de valorisation (jours)", 1, 3650, int(conf.get("jours_valorisation", 365)),
                                key="retro_jours")
        if st.button("Lancer la rétroaction", type="primary", key="retro_go"):
            historique: list[dict] = []
            with st.spinner("Rétroaction en cours…"):
                try:
                    res = retroaction_m5_m3(db, scenario, iterations=iterations, jours=jours, historique=historique)
                    st.session_state[f"retro_{scenario}"] = (historique, [(r.module, r.statut, r.message) for r in res])
                except ValueError as e:
                    st.error(str(e))
        if f"retro_{scenario}" in st.session_state:
            historique, runs = st.session_state[f"retro_{scenario}"]
            h = pd.DataFrame(historique).rename(columns={
                "iteration": "Itération", "cout_m3_reel": "Coût réel M3 (DT)", "objectif_m5": "Objectif M5 (DT)",
                "liens_satures": "Liens limitants", "liens_corriges": "Coûts corrigés (DT/Gbps)"})
            st.dataframe(h, hide_index=True, use_container_width=True,
                         column_config={"Coût réel M3 (DT)": _N(format="localized"),
                                        "Objectif M5 (DT)": _N(format="%.1f")})
            if len(historique) == 1:
                st.success("Aucun lien fibre limitant : la rétroaction s'arrête tout de suite, le réseau de M3 "
                           "est déjà bien dimensionné pour le routage de M5.")
            else:
                st.caption("Le coût réel de M3 est recalculé avec les coûts d'origine : la correction de k ne sert "
                           "qu'à guider M3, elle ne change pas ce que la fibre coûte vraiment.")
                echecs = [(m, s, msg) for m, s, msg in runs if s not in ("optimal", "limite_temps_solution")]
                for m, s, msg in echecs:
                    st.warning(f"{m} : {s} · {msg}")
