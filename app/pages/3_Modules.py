"""Page 3 · Modules : un onglet par module (chaque membre remplit le sien)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="Modules", layout="wide")
st.title("Modules")

ONGLETS = [
    ("M1 Antennes", "PLNE", "Membre 1"),
    ("M2 Fréquences", "PLM", "Membre 2"),
    ("M3 Backbone", "PLM", "Membre 3"),
    ("M4 Sécurisation", "PLM", "Membre 4"),
    ("M5 Routage", "PL", "Membre 5"),
    ("M6 Énergie", "PL", "Membre 6"),
    ("M7 Maintenance", "PLNE", "Membre 7"),
]

for tab, (titre, classe, resp) in zip(st.tabs([o[0] for o in ONGLETS]), ONGLETS):
    with tab:
        st.subheader(f"{titre} · {classe}")
        st.caption(f"Responsable : {resp}")
        # TODO : paramètres modifiables, bouton « Résoudre », KPI, graphique Plotly ou carte Folium, export
        st.info("Onglet à compléter à l'étape 2.")
