"""Page 4 · Scénarios : créer, lancer, comparer jusqu'à 3 scénarios (Membre 3)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app.components import ui  # noqa: E402
from app.components.export import vers_excel  # noqa: E402
from app.components.kpi import formater  # noqa: E402
from core.base_module import STATUTS_OK  # noqa: E402
from core.config import settings  # noqa: E402
from core.db import init_db  # noqa: E402
from core.scenarios import SCENARIOS_PREDEFINIS, definition, enregistrer, lancer_scenario  # noqa: E402

ui.configurer_page("Scénarios", ":material/compare_arrows:")
ui.entete("Scénarios", "Lancer les scénarios de planification (P1 à P3) et de panne (D1 à D3), en créer de "
          "nouveaux, puis comparer jusqu'à trois scénarios côte à côte.", surtitre="Optimisation")
db = init_db()
REFERENCE = settings()["scenario_reference"]

# Colonnes modifiables depuis la page (table -> colonnes numériques pertinentes)
MODIFIABLES = {
    "zones_demande": ["nb_users", "debit_mbps_user"],
    "sites_candidats": ["cout_install", "capa_users", "capa_mbps", "portee_km"],
    "liens_candidats": ["cout_fixe", "cout_capa", "capa_max_gbps"],
    "noeuds_backbone": ["capa_sortie_gbps"],
    "canaux": ["cout_activation"],
}


def _tous(db) -> dict[str, dict]:
    sc = db.lire("scenarios")
    perso = {r.scenario_id: definition(db, r.scenario_id) for r in sc.itertuples()
             if r.scenario_id not in SCENARIOS_PREDEFINIS}
    return SCENARIOS_PREDEFINIS | perso


def _texte_modifs(modifs: list[dict]) -> str:
    morceaux = []
    for m in modifs:
        if "table" in m:
            cible = m.get("cle") or m.get("colonne")
            filtre = "".join(f" ({k} = {v})" for k, v in m.items()
                             if k not in {"table", "cle", "colonne", "facteur", "valeur"})
            op = f"× {m['facteur']:g}" if "facteur" in m else f"= {m['valeur']}"
            morceaux.append(f"{m['table']}.{cible}{filtre} {op}")
        else:
            morceaux.append(json.dumps(m, ensure_ascii=False))
    return " ; ".join(morceaux) or "aucune"


# ---------------------------------------------------------------------- liste et lancement
scenarios = _tous(db)
st.subheader("Scénarios disponibles")
st.dataframe(pd.DataFrame([{"Scénario": k, "Type": v["type"], "Description": v["description"],
                            "Modifications": _texte_modifs(v["modifs"])} for k, v in scenarios.items()]),
             hide_index=True, use_container_width=True)

c1, c2 = st.columns([2, 1])
choix = c1.multiselect("Scénarios à lancer", list(scenarios), default=[], key="sc_lancer",
                       help=f"Les scénarios de panne gèlent le réseau de {REFERENCE} : le lancer en premier.")
if c2.button("Lancer", type="primary", disabled=not choix, key="sc_go"):
    ordre = sorted(choix, key=lambda s: scenarios[s]["type"] == "panne")  # référence et planification d'abord
    for sid in ordre:
        with st.status(f"Scénario {sid}", expanded=False) as statut:
            try:
                res = lancer_scenario(db, sid, progression=lambda nom, r: st.write(
                    f"{nom} : {r.statut}{' · ' + r.message if r.message and not r.ok else ''}"))
            except (ValueError, KeyError) as e:
                statut.update(label=f"Scénario {sid} : {e}", state="error")
                continue
            echecs = [r for r in res if not r.ok]
            statut.update(label=f"Scénario {sid} : {len(res) - len(echecs)} module(s) résolu(s)"
                                + (f", arrêt sur {echecs[-1].module}" if echecs else ""),
                          state="error" if echecs and echecs[-1].module in ("M1", "M2", "M3") else "complete")

# ---------------------------------------------------------------------- création
with st.expander("Créer un scénario de planification"):
    a, b, c = st.columns(3)
    nouvel_id = a.text_input("Identifiant", "P4", key="sc_id")
    description = a.text_input("Description", "", key="sc_desc")
    table = b.selectbox("Table", ["parametres"] + list(MODIFIABLES), key="sc_table")
    if table == "parametres":
        cible = b.selectbox("Paramètre", sorted(db.lire("parametres").cle), key="sc_cle")
    else:
        cible = b.selectbox("Colonne", MODIFIABLES[table], key="sc_col")
    facteur = c.number_input("Facteur multiplicatif", 0.0, 10.0, 1.2, 0.05, key="sc_facteur")
    modifs = st.session_state.setdefault("sc_modifs", [])
    if c.button("Ajouter la modification", key="sc_ajout"):
        modifs.append({"table": table, ("cle" if table == "parametres" else "colonne"): cible, "facteur": facteur})
    st.write("Modifications :", _texte_modifs(modifs))
    g, d = st.columns(2)
    if g.button("Enregistrer le scénario", disabled=not modifs, key="sc_enreg"):
        if nouvel_id in SCENARIOS_PREDEFINIS:
            st.error("Cet identifiant est réservé à un scénario prédéfini.")
        else:
            enregistrer(db, nouvel_id, "planification", description or _texte_modifs(modifs), list(modifs))
            st.session_state["sc_modifs"] = []
            st.rerun()
    if d.button("Vider", key="sc_vider"):
        st.session_state["sc_modifs"] = []
        st.rerun()

# ---------------------------------------------------------------------- comparaison
st.subheader("Comparaison côte à côte")
runs = db.lire("runs")
lances = sorted(runs.scenario_id.unique())
if not lances:
    st.info("Aucun scénario lancé pour l'instant.")
    st.stop()
compares = st.multiselect("Scénarios à comparer (3 au plus)", lances, max_selections=3,
                          default=[s for s in ["S0", "P1", "P3"] if s in lances][:3], key="sc_comparer")
if not compares:
    st.stop()

derniers = (runs[runs.scenario_id.isin(compares)].sort_values("run_id")
            .groupby(["scenario_id", "module"]).tail(1))
statuts = derniers.pivot(index="module", columns="scenario_id", values="statut").reindex(columns=compares)
st.markdown("**Statut du dernier run de chaque module**")
st.dataframe(statuts, use_container_width=True)

lignes = []
for r in derniers.itertuples():
    if r.statut in STATUTS_OK:
        for k in json.loads(r.kpi_json or "[]"):
            lignes.append({"Module": r.module, "Indicateur": k["nom"], "Unité": k.get("unite", ""),
                           "scenario_id": r.scenario_id, "valeur": k["valeur"]})
if not lignes:
    st.info("Aucun KPI disponible pour ces scénarios.")
    st.stop()
kpi = pd.DataFrame(lignes).pivot_table(index=["Module", "Indicateur", "Unité"], columns="scenario_id",
                                       values="valeur", aggfunc="first", sort=False).reindex(columns=compares)
ref = compares[0]
if len(compares) > 1:
    for s in compares[1:]:
        # certains KPI sont du texte (ex. M7 « Retour au dépôt : 15h56 ») : pas d'écart en % pour eux
        a, b = pd.to_numeric(kpi[s], errors="coerce"), pd.to_numeric(kpi[ref], errors="coerce")
        kpi[f"{s} vs {ref} (%)"] = ((a - b) / b.abs() * 100).where(b != 0).round(1)
st.markdown(f"**Indicateurs** (écarts relatifs par rapport à {ref})")
# affichage : colonnes de valeurs en texte (elles mélangent nombres et texte, ex. « 15h56 »)
affiche = kpi.copy()
for s in compares:
    affiche[s] = affiche[s].map(lambda v: "—" if v is None or (isinstance(v, float) and pd.isna(v)) else formater(v))
st.dataframe(affiche.reset_index(), hide_index=True, use_container_width=True)
st.download_button("Exporter la comparaison en Excel", key="sc_export",
                   data=vers_excel({"statuts": statuts.reset_index(), "kpi": kpi.reset_index()}),
                   file_name=f"comparaison_{'_'.join(compares)}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
