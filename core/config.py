"""Lecture de config/settings.yaml et chemins absolus du projet."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parent.parent
FICHIER_SETTINGS = RACINE / "config" / "settings.yaml"


@lru_cache(maxsize=1)
def settings() -> dict:
    with open(FICHIER_SETTINGS, encoding="utf-8") as f:
        return yaml.safe_load(f)


def chemin(cle: str) -> Path:
    """Chemin absolu d'une entrée de la section `chemins` (data_raw, db, fixtures)."""
    return RACINE / settings()["chemins"][cle]
