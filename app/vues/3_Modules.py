"""Page 3 · Modules : un module à la fois, choisi dans la barre du haut.

Le contenu de chaque module vit dans app/onglets/m<k>.py (fonction afficher(db)) :
chaque membre ne modifie que son fichier, pas cette page. Seul le module choisi est construit,
ce qui rend la page rapide (avant, les 7 onglets, cartes comprises, étaient calculés à chaque clic).
"""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

from app.components import ui  # noqa: E402
from core.db import init_db  # noqa: E402

ui.configurer_page("Modules", ":material/tune:")
db = init_db()
ui.entete("Modules", "Paramétrer et résoudre chaque modèle, puis lire ses résultats : indicateurs, cartes, "
          "graphiques, tables et export Excel.", surtitre="Optimisation")

codes = list(ui.MODULES)
# « module_actif » : module demandé depuis une autre page (bouton Ouvrir du tableau de bord)
demande = st.session_state.pop("module_actif", None)
if demande in codes:
    st.session_state["module_choix"] = demande
st.session_state.setdefault("module_choix", codes[0])
choix = st.segmented_control(
    "Module", codes, key="module_choix", label_visibility="collapsed",
    format_func=lambda c: f"{c} · {ui.MODULES[c]['nom']}")
code = choix or codes[0]

runs = db.lire("runs")
du_module = runs[runs.module == code].sort_values("run_id")
dernier = du_module.iloc[-1] if not du_module.empty else None
ui.fiche_module(code, dernier)

nom = f"app.onglets.{code.lower()}"
try:
    onglet = importlib.import_module(nom)
except ModuleNotFoundError as e:
    if e.name != nom:  # dépendance manquante dans l'onglet : on montre la vraie erreur
        raise
    ui.vide(f"Onglet à compléter : créer <code>app/onglets/{code.lower()}.py</code> avec une fonction "
            "<code>afficher(db)</code>.")
else:
    onglet.afficher(db)
