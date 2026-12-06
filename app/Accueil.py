"""Page 1 · Accueil et données (socle : Membre 7).

Lancement :  python -m streamlit run app/Accueil.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from core.db import TABLES_ENTREE, init_db  # noqa: E402

st.set_page_config(page_title="TunisNet-Opt", page_icon="📡", layout="wide")

st.title("TunisNet-Opt")
st.caption("Optimisation d'un réseau mobile 4G/5G sur le Grand Tunis : 7 modules Gurobi interconnectés")

db = init_db()

st.subheader("Chaîne des modules")
st.markdown(
    "**M1** Antennes (PLNE) → **M2** Fréquences (PLM) · **M3** Backbone (PLM) → "
    "**M4** Sécurisation (PLM) → **M5** Routage (PL) → **M6** Énergie (PL) → **M7** Maintenance (PLNE)"
)
# TODO Membre 7 : schéma d'interconnexion (image dans rapport/figures)

st.subheader("Données chargées")
# TODO Membre 7 : import glisser-déposer (st.file_uploader) -> core.loader.charger(fichiers=...)
cols = st.columns(4)
for k, table in enumerate(TABLES_ENTREE):
    n = len(db.lire(table))
    cols[k % 4].metric(table, f"{n} lignes")
