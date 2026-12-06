"""Cartes Folium centrées sur le Grand Tunis (Membre 7)."""
import folium

CENTRE_TUNIS = (36.8065, 10.1815)


def carte_tunis(zoom: int = 11) -> folium.Map:
    # Fond OpenStreetMap : les fonds CARTO (cartodbpositron) exigent désormais une clé d'API.
    return folium.Map(location=CENTRE_TUNIS, zoom_start=zoom, tiles="OpenStreetMap")


def cadrer(m: folium.Map, lats, lons, marge: float = 0.01) -> folium.Map:
    """Ajuste le zoom pour que tous les points soient visibles."""
    m.fit_bounds([[min(lats) - marge, min(lons) - marge], [max(lats) + marge, max(lons) + marge]])
    return m

# TODO : ajouter_sites(...), ajouter_liens(..., couleur_par=...), ajouter_tournee(...)
