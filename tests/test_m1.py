import pytest

pytestmark = pytest.mark.skip(reason="M1 pas encore implémenté")


def test_m1_resout_sur_mini(db_mini):
    from modules.m1_antennes.model import M1Antennes
    r = M1Antennes(db_mini, "test").executer()
    assert r.ok, r.message
