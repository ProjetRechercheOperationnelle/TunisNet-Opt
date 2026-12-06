"""Fixtures communes (responsable : Membre 6)."""
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from core.db import init_db  # noqa: E402


@pytest.fixture
def db_vide(tmp_path):
    """Base temporaire avec le schéma, sans données."""
    return init_db(tmp_path / "test.db")


@pytest.fixture
def db_mini(tmp_path):
    """Base temporaire chargée avec le jeu `mini` (tests/fixtures/mini/).
    Produit par : python generator/generate_data.py --taille mini --sortie tests/fixtures/mini"""
    from core.loader import charger
    dossier = RACINE / "tests" / "fixtures" / "mini"
    if not dossier.exists():
        pytest.skip("Jeu mini absent : lancer le générateur avec --taille mini")
    return charger(dossier, init_db(tmp_path / "mini.db"))
