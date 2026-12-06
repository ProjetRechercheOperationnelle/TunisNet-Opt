"""Affichage des KPI renvoyés par OptimModule.kpis() (Membre 7)."""
import streamlit as st


def formater(valeur) -> str:
    """12345 -> « 12 345 », 75.0 -> « 75.0 » (espace insécable comme séparateur de milliers)."""
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        return str(valeur)
    if isinstance(valeur, int):
        return f"{int(valeur):,}".replace(",", " ")
    return f"{valeur:,.1f}".replace(",", " ")


def afficher_kpis(kpis: list[dict], par_ligne: int = 4) -> None:
    cols = st.columns(par_ligne)
    for k, item in enumerate(kpis):
        unite = f" {item.get('unite', '')}" if item.get("unite") else ""
        cols[k % par_ligne].metric(item["nom"], f"{formater(item['valeur'])}{unite}")
