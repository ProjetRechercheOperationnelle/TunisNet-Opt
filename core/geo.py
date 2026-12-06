"""Outils géographiques partagés (générateur, M1, M2, M7)."""
from __future__ import annotations

import numpy as np

RAYON_TERRE_KM = 6371.0
CENTRE_TUNIS = (36.8065, 10.1815)


def haversine_km(lat1, lon1, lat2, lon2):
    """Distance à vol d'oiseau en km ; accepte des scalaires ou des tableaux numpy."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * RAYON_TERRE_KM * np.arcsin(np.sqrt(a))


def matrice_distances(lat_a, lon_a, lat_b, lon_b) -> np.ndarray:
    """Matrice |A| x |B| des distances en km."""
    lat_a, lon_a = np.asarray(lat_a)[:, None], np.asarray(lon_a)[:, None]
    lat_b, lon_b = np.asarray(lat_b)[None, :], np.asarray(lon_b)[None, :]
    return haversine_km(lat_a, lon_a, lat_b, lon_b)
