"""Page 2 · Chaîne complète : exécution, état des modules, indicateurs, export (Membres 2 et 7).

Un scénario de référence ou de planification lance la chaîne complète (M1 -> M7) ; un scénario de
panne lance la chaîne d'exploitation (M1 -> M5 -> M6 -> M7) sur le réseau gelé de la référence.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app.components import ui  # noqa: E402
from app.components.export import vers_excel  # noqa: E402
from app.components.kpi import afficher_kpis  # noqa: E402
from core.base_module import STATUTS_OK  # noqa: E402
from core.config import settings  # noqa: E402
from core.db import init_db  # noqa: E402
from core.pipeline import ORDRE  # noqa: E402
from core.scenarios import SCENARIOS_PREDEFINIS, definition, lancer_scenario  # noqa: E402

ui.configurer_page("Chaîne complète", ":material/account_tree:")
db = init_db()
REFERENCE = settings()["scenario_reference"]
ui.entete("Chaîne complète", "Exécuter les modules dans l'ordre, chacun lisant les résultats des précédents. "
          "Un module principal qui échoue arrête la chaîne ; un module complémentaire donne un avertissement.",
          surtitre="Vue d'ensemble")

perso = [s for s in db.lire("scenarios").scenario_id if s not in SCENARIOS_PREDEFINIS]
tous = list(SCENARIOS_PREDEFINIS) + sorted(perso)

# ---------------------------------------------------------------------- lancement
with st.container(border=True):
    c1, c2, c3 = st.columns([1, 2, 1], vertical_alignment="bottom")
    scenario = c1.selectbox("Scénario", tous, index=tous.index(REFERENCE), key="chaine_scenario")
    d = definition(db, scenario)
    mode = "exploitation" if d["type"] == "panne" else "complete"
    etapes = ORDRE[mode]
    c2.markdown(f"**{ui.TYPES_SCENARIO.get(d['type'], d['type'])}** · {d['description']}<br>"
                f"<span style='color:#7B8794;font-size:0.85rem'>Chaîne {'d’exploitation' if mode == 'exploitation' else 'complète'} : "
                f"{' → '.join(etapes)}</span>", unsafe_allow_html=True)
    lancer = c3.button("Exécuter la chaîne", type="primary", icon=":material/play_arrow:",
                       use_container_width=True, key="chaine_go")
    if d["type"] == "panne" and db.lire("out_m1", REFERENCE).empty:
        st.warning(f"Un scénario de panne gèle le réseau de {REFERENCE} : exécuter d'abord {REFERENCE}.")

if lancer:
    barre = st.progress(0.0, text="Démarrage…")
    with st.status(f"Chaîne du scénario {scenario}", expanded=True) as statut:
        faits: list[str] = []

        def _progression(nom, r):
            faits.append(nom)
            libelle = ui.STATUTS.get(r.statut, ui.STATUTS["erreur"])[0]
            temps = f" en {r.temps_s:.2f} s" if r.temps_s is not None else ""
            st.markdown(f"{ui.badge(r.statut)} **{nom}** · {ui.MODULES[nom]['nom']}{temps}"
                        + (f" — {r.message}" if r.message and not r.ok else ""), unsafe_allow_html=True)
            barre.progress(min(len(faits) / len(etapes), 1.0), text=f"{nom} : {libelle}")

        try:
            res = lancer_scenario(db, scenario, progression=_progression)
        except (ValueError, KeyError) as e:
            statut.update(label=f"Scénario {scenario} : {e}", state="error")
            res = []
        echecs = [r for r in res if not r.ok]
        bloquant = [r for r in echecs if ui.MODULES[r.module]["principal"]]
        if res:
            statut.update(label=f"Scénario {scenario} : {len(res) - len(echecs)} module(s) sur {len(res)} résolu(s)"
                                + (f", arrêt sur {bloquant[-1].module}" if bloquant else ""),
                          state="error" if bloquant else "complete", expanded=bool(echecs))
    barre.empty()

# ---------------------------------------------------------------------- état
derniers = ui.derniers_runs(db, scenario)
st.subheader(f"Dernier calcul de {scenario}")
if derniers.empty:
    ui.vide("Ce scénario n'a pas encore été calculé : cliquez sur <b>Exécuter la chaîne</b>.")
    st.stop()

cols = st.columns(len(etapes))
for col, code in zip(cols, etapes):
    col.markdown(ui.carte_module(code, derniers.loc[code] if code in derniers.index else None),
                 unsafe_allow_html=True)
messages = derniers[~derniers.statut.isin(STATUTS_OK) & derniers.message.notna()]
for code, r in messages.iterrows():
    st.error(f"**{code}** · {r.message}")

# ---------------------------------------------------------------------- indicateurs
st.subheader("Indicateurs par module")
avec_kpi = [c for c in etapes if c in derniers.index and derniers.loc[c].statut in STATUTS_OK]
lignes = []
if avec_kpi:
    for tab, code in zip(st.tabs([f"{c} · {ui.MODULES[c]['nom']}" for c in avec_kpi]), avec_kpi):
        kpis = json.loads(derniers.loc[code].kpi_json or "[]")
        lignes += [{"Module": code, "Indicateur": k["nom"], "Valeur": k["valeur"], "Unité": k.get("unite", "")}
                   for k in kpis]
        with tab:
            afficher_kpis(kpis, par_ligne=4)
else:
    ui.vide("Aucun module n'a abouti pour ce scénario.")

etat = derniers.reset_index()[["module", "statut", "objectif", "temps_s", "horodatage", "message"]]
st.download_button("Exporter le scénario en Excel", icon=":material/download:", key="chaine_export",
                   data=vers_excel({"statuts": etat, "kpi": pd.DataFrame(lignes)}),
                   file_name=f"chaine_{scenario}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
