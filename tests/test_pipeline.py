import pytest

pytestmark = pytest.mark.skip(reason="Chaîne pas encore intégrée (étape 3)")


def test_chaine_complete_mini(db_mini):
    from core.pipeline import executer_chaine
    assert all(r.ok for r in executer_chaine(db_mini, "test", "complete"))


def test_exploitation_mini(db_mini):
    from core.pipeline import executer_chaine
    executer_chaine(db_mini, "ref", "complete")
    assert all(r.ok for r in executer_chaine(db_mini, "panne", "exploitation"))
