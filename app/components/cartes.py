"""Cartes Folium centrées sur le Grand Tunis (Membre 7)."""
import folium

CENTRE_TUNIS = (36.8065, 10.1815)


def carte_tunis(zoom: int = 11) -> folium.Map:
    return folium.Map(location=CENTRE_TUNIS, zoom_start=zoom, tiles="cartodbpositron")

# TODO : ajouter_sites(...), ajouter_liens(..., couleur_par=...), ajouter_tournee(...)
