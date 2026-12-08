"""Page 1 · Tableau de bord (socle : Membre 7).

État de la chaîne pour un scénario, indicateurs clés des 7 modules, carte de synthèse du réseau
(stations, fibre, secours) et schéma des échanges de données entre modules.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import folium  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from streamlit_folium import st_folium  # noqa: E402

from app.components import ui  # noqa: E402
from app.components.cartes import cadrer, carte_tunis  # noqa: E402
from app.components.kpi import formater  # noqa: E402
from core.config import settings  # noqa: E402
from core.db import TABLES_ENTREE, init_db  # noqa: E402

ui.configurer_page("Tableau de bord", ":material/dashboard:")
db = init_db()
REFERENCE = settings()["scenario_reference"]

# Indicateurs mis en avant : (module, nom du KPI dans runs.kpi_json, libellé affiché)
CLES = [
    ("M1", "Taux de couverture", "Couverture des abonnés"),
    ("M2", "Coût des licences", "Licences de fréquences"),
    ("M3", "Coût actualisé total", "Coût du backbone"),
    ("M4", "Coupures entièrement protégées", "Coupures protégées"),
    ("M5", "Demande servie", "Demande acheminée"),
    ("M6", "Coût énergétique journalier", "Énergie par jour"),
    ("M7", "Priorité traitée", "Maintenance traitée"),
]
# Échanges de données entre modules (pour le schéma)
FLUX = [("M1", "M2"), ("M1", "M3"), ("M3", "M4"), ("M2", "M5"), ("M3", "M5"), ("M4", "M5"),
        ("M1", "M6"), ("M2", "M6"), ("M1", "M7"), ("M4", "M7"), ("M6", "M7"), ("M5", "M3")]

ui.entete("Tableau de bord", "Planification d'un réseau mobile 4G/5G sur le Grand Tunis : 7 modèles Gurobi "
          "reliés par une base commune, de l'implantation des antennes à la tournée de maintenance.",
          surtitre="TunisNet-Opt")

runs = db.lire("runs")
scenarios = sorted(runs.scenario_id.unique()) if not runs.empty else []

if not scenarios:
    ui.vide("<b>Aucun calcul pour l'instant.</b><br>Lancez la chaîne complète sur le scénario de référence "
            f"{REFERENCE} pour remplir ce tableau de bord.")
    st.write("")
    c = st.columns([1, 1, 1])[1]
    c.page_link(str(Path(__file__).resolve().parent / "2_Chaine.py"), label="Lancer la chaîne complète", icon=":material/play_arrow:")
else:
    gauche, droite = st.columns([1, 2])
    scenario = gauche.selectbox("Scénario affiché", scenarios,
                                index=scenarios.index(REFERENCE) if REFERENCE in scenarios else 0,
                                key="accueil_scenario")
    sc = db.lire("scenarios").set_index("scenario_id")
    if scenario in sc.index:
        ligne = sc.loc[scenario]
        base = f" · réseau gelé de {ligne.base_scenario_id}" if isinstance(ligne.base_scenario_id, str) else ""
        droite.markdown(f"<div style='padding-top:1.9rem;color:#52606D'><b>{ui.TYPES_SCENARIO.get(ligne.type, ligne.type)}</b> · "
                        f"{ligne.description}{base}</div>", unsafe_allow_html=True)
    derniers = ui.derniers_runs(db, scenario)

    # ------------------------------------------------------------------ état de la chaîne
    st.subheader("État de la chaîne")
    cols = st.columns(7)
    for col, code in zip(cols, ui.MODULES):
        run = derniers.loc[code] if code in derniers.index else None
        col.markdown(ui.carte_module(code, run), unsafe_allow_html=True)
        if col.button("Ouvrir", key=f"ouvrir_{code}", use_container_width=True, type="tertiary",
                      icon=":material/arrow_forward:"):
            st.session_state["module_actif"] = code
            st.switch_page(str(Path(__file__).resolve().parent / "3_Modules.py"))

    # ------------------------------------------------------------------ indicateurs clés
    st.subheader("Indicateurs clés")
    valeurs = []
    for code, nom, libelle in CLES:
        k = None
        if code in derniers.index and derniers.loc[code].statut in ("optimal", "limite_temps_solution"):
            k = next((x for x in json.loads(derniers.loc[code].kpi_json or "[]") if x["nom"] == nom), None)
        texte = "—" if k is None else f"{formater(k['valeur'])} {k.get('unite') or ''}".strip()
        valeurs.append((f"{code} · {libelle}", texte, ui.MODULES[code]["nom"]))
    temps = derniers.temps_s.sum() if not derniers.empty else 0.0
    valeurs.append(("Calcul de la chaîne", f"{formater(float(temps))} s", "somme des temps Gurobi"))
    for ligne_kpi in (valeurs[:4], valeurs[4:]):
        for col, (label, texte, aide) in zip(st.columns(4), ligne_kpi):
            col.metric(label, texte, help=aide)

    # ------------------------------------------------------------------ carte et schéma
    def _sortie(table: str) -> pd.DataFrame:
        df = db.lire(table, scenario)
        if df.empty and scenario in sc.index and isinstance(sc.loc[scenario].base_scenario_id, str):
            df = db.lire(table, sc.loc[scenario].base_scenario_id)
        return df

    carte_col, schema_col = st.columns([3, 2])
    with carte_col:
        st.subheader("Le réseau")
        out1, out3, out4 = db.lire("out_m1", scenario), _sortie("out_m3"), _sortie("out_m4")
        sites = db.lire("sites_candidats").set_index("site_id")
        noeuds = db.lire("noeuds_backbone").set_index("node_id")
        if out1.empty:
            ui.vide("M1 n'a pas été résolu pour ce scénario.")
        else:
            ouverts = set(out1[(out1.type == "site") & (out1.ouvert == 1)].site_id)
            coupes = out4[(out4.type == "coupure") & (out4.non_protege_mbps.fillna(0) > 1e-3)]
            vulnerables = set(coupes.site_id.dropna())
            pos = pd.concat([noeuds[["lat", "lon"]], sites[["lat", "lon"]]])
            m = carte_tunis(zoom=11)
            liens = db.lire("liens_candidats").set_index("link_id")
            if not out3.empty:
                der = out3[(out3.t == out3.t.max()) & (out3.actif == 1)]
                for l in der.link_id:
                    u, v = liens.u[l], liens.v[l]
                    folium.PolyLine([(pos.lat[u], pos.lon[u]), (pos.lat[v], pos.lon[v])], color="#1F2933",
                                    weight=3, opacity=0.8, tooltip=f"{l} · fibre ({u} – {v})").add_to(m)
            if not out4.empty:
                for l in out4[(out4.type == "lien") & (out4.secours_construit == 1)].link_id:
                    u, v = liens.u[l], liens.v[l]
                    folium.PolyLine([(pos.lat[u], pos.lon[u]), (pos.lat[v], pos.lon[v])], color=ui.ORANGE,
                                    weight=4, dash_array="6 6", tooltip=f"{l} · secours M4").add_to(m)
            for s, r in sites.iterrows():
                if s in ouverts:
                    couleur = ui.ROUGE if s in vulnerables else ui.VERT
                    etat = "non protégé contre une coupure" if s in vulnerables else "ouvert"
                    folium.CircleMarker((r.lat, r.lon), radius=6, color="white", weight=1.5, fill=True,
                                        fill_color=couleur, fill_opacity=1, tooltip=f"<b>{s}</b> · {etat}").add_to(m)
                else:
                    folium.CircleMarker((r.lat, r.lon), radius=3, color=ui.GRIS, weight=1, fill=True,
                                        fill_opacity=0.4, tooltip=f"{s} · non ouvert").add_to(m)
            for nid, n in noeuds.iterrows():
                folium.CircleMarker((n.lat, n.lon), radius=8, color="white", weight=2, fill=True,
                                    fill_color=ui.ROUGE if n.type == "coeur" else ui.BLEU, fill_opacity=1,
                                    tooltip=f"<b>{nid}</b> · {n.type}").add_to(m)
            st_folium(cadrer(m, pos.lat, pos.lon), height=470, use_container_width=True, returned_objects=[],
                      key=f"accueil_carte_{scenario}")
            st.caption(f"{len(ouverts)} stations ouvertes (vert ; rouge si une coupure de fibre les prive de "
                       "trafic), fibre de M3 en noir, secours de M4 en orange pointillé, nœuds cœur en rouge "
                       "et d'agrégation en bleu.")
    with schema_col:
        st.subheader("Les échanges entre modules")
        lignes = []
        for code, mod in ui.MODULES.items():
            statut = derniers.loc[code].statut if code in derniers.index else None
            _, couleur, fond = ui.STATUTS.get(statut, ui.STATUTS[None])
            lignes.append(f'{code} [label="{code}\\n{mod["nom"]}", style="filled,rounded", shape=box, '
                          f'fillcolor="{fond}", color="{couleur}", fontcolor="#1F2933", penwidth=1.6];')
        retro = ' [style=dashed, color="#9AA5B1", label="π", constraint=false]'
        aretes = [f"{a} -> {b}{retro if (a, b) == ('M5', 'M3') else ''};" for a, b in FLUX]
        dot = ('digraph { rankdir=TB; bgcolor="transparent"; nodesep=0.3; ranksep=0.35; '
               'node [fontname="Helvetica", fontsize=15, margin="0.18,0.08"]; '
               'edge [color="#7B8794", arrowsize=0.7, fontname="Helvetica", fontsize=10]; '
               + " ".join(lignes + aretes) + " }")
        st.graphviz_chart(dot, use_container_width=True)
        st.caption("Chaque flèche est une table de la base commune. La flèche pointillée est la rétroaction "
                   "M5 → M3 par les valeurs duales π. Couleur des modules : statut du dernier calcul.")

# ---------------------------------------------------------------------- données
with st.expander("Données d'entrée chargées", icon=":material/database:"):
    comptes = pd.DataFrame([{"Table": t, "Lignes": len(db.lire(t))} for t in TABLES_ENTREE])
    st.dataframe(comptes, hide_index=True, use_container_width=True)
