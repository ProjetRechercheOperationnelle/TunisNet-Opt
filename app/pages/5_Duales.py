"""Page 5 · Valeurs duales de M5 (π, ν, μ) et M6 (λ) et recommandations (Membre 5)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="Duales", layout="wide")
st.title("Valeurs duales")

# TODO Membre 5 : carte des liens colorés par π, stations par ν, λ de M6 par créneau,
# tableau des liens / stations / sites à renforcer en priorité.
st.info("À implémenter à l'étape 4.")
