"""Affichage des KPI renvoyés par OptimModule.kpis() (Membre 7)."""
import streamlit as st


def afficher_kpis(kpis: list[dict], par_ligne: int = 4) -> None:
    cols = st.columns(par_ligne)
    for k, item in enumerate(kpis):
        unite = f" {item.get('unite', '')}" if item.get("unite") else ""
        cols[k % par_ligne].metric(item["nom"], f"{item['valeur']}{unite}")
