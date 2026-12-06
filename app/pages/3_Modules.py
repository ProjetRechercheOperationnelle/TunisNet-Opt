"""Page 3 · Modules : un onglet par module.

Le contenu de chaque onglet vit dans app/onglets/m<k>.py (fonction afficher(db)) :
chaque membre ne modifie que son fichier, pas cette page.
"""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

from core.db import init_db  # noqa: E402

st.set_page_config(page_title="Modules", layout="wide")
st.title("Modules")

ONGLETS = [
    ("m1", "M1 Antennes", "PLNE", "Membre 1"),
    ("m2", "M2 Fréquences", "PLM", "Membre 2"),
    ("m3", "M3 Backbone", "PLM", "Membre 3"),
    ("m4", "M4 Sécurisation", "PLM", "Membre 4"),
    ("m5", "M5 Routage", "PL", "Membre 5"),
    ("m6", "M6 Énergie", "PL", "Membre 6"),
    ("m7", "M7 Maintenance", "PLNE", "Membre 7"),
]

db = init_db()

for tab, (cle, titre, classe, resp) in zip(st.tabs([o[1] for o in ONGLETS]), ONGLETS):
    with tab:
        st.subheader(f"{titre} · {classe}")
        st.caption(f"Responsable : {resp}")
        nom = f"app.onglets.{cle}"
        try:
            onglet = importlib.import_module(nom)
        except ModuleNotFoundError as e:
            if e.name != nom:  # dépendance manquante dans l'onglet : on montre la vraie erreur
                raise
            st.info(f"Onglet à compléter : créer app/onglets/{cle}.py avec une fonction afficher(db).")
            continue
        onglet.afficher(db)
