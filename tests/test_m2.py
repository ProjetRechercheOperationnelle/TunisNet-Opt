import pytest

pytestmark = pytest.mark.skip(reason="M2 pas encore implémenté")


def test_m2_resout_sur_mini(db_mini):
    from modules.m2_frequences.model import M2Frequences
    r = M2Frequences(db_mini, "test").executer()
    assert r.ok, r.message
