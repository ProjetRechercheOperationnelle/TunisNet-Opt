"""Page 2 · Chaîne complète : exécution, état des modules, KPI globaux, carte, export."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="Chaîne complète", layout="wide")
st.title("Chaîne complète")

# TODO Membre 2 / Membre 7 :
# - bouton « Exécuter toute la chaîne » -> core.pipeline.executer_chaine(db, scenario_id, progression=...)
# - barre de progression, état vert / orange / rouge par module (table runs)
# - KPI globaux, carte de synthèse, export Excel / CSV (app/components/export.py)
st.info("À implémenter à l'étape 3.")
