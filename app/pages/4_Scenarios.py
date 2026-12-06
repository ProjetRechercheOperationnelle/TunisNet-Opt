"""Page 4 · Scénarios : créer, lancer, comparer jusqu'à 3 scénarios (Membre 3)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from core.scenarios import SCENARIOS_PREDEFINIS  # noqa: E402

st.set_page_config(page_title="Scénarios", layout="wide")
st.title("Scénarios")

st.dataframe(pd.DataFrame([{"id": k, "type": v["type"], "description": v["description"]}
                           for k, v in SCENARIOS_PREDEFINIS.items()]), hide_index=True)
# TODO Membre 3 : création, lancement (core.scenarios.lancer_scenario), comparaison côte à côte
st.info("À implémenter à l'étape 5.")
