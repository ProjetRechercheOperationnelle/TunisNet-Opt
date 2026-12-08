"""Point d'entrée de l'application (socle : Membre 7) : navigation entre les pages.

Lancement :  python -m streamlit run app/Accueil.py

Les pages vivent dans app/vues/ : surtout pas app/pages/, car Streamlit passerait alors dans son
ancien mode multipage et ignorerait st.navigation. Ce fichier ne fait que les déclarer, avec leur titre, leur
icône et leur section dans la barre latérale.
"""
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))

import streamlit as st  # noqa: E402

from app.components.ui import marque_sidebar  # noqa: E402

st.set_page_config(page_title="TunisNet-Opt", page_icon=":material/cell_tower:", layout="wide")


def _page(fichier: str, titre: str, icone: str, defaut: bool = False) -> st.Page:
    return st.Page(str(ICI / "vues" / fichier), title=titre, icon=icone, default=defaut)


navigation = st.navigation({
    "Vue d'ensemble": [
        _page("1_Accueil.py", "Tableau de bord", ":material/dashboard:", defaut=True),
        _page("2_Chaine.py", "Chaîne complète", ":material/account_tree:"),
    ],
    "Optimisation": [
        _page("3_Modules.py", "Modules", ":material/tune:"),
        _page("4_Scenarios.py", "Scénarios", ":material/compare_arrows:"),
    ],
    "Analyse": [
        _page("5_Duales.py", "Valeurs duales", ":material/insights:"),
    ],
})
marque_sidebar()
navigation.run()
