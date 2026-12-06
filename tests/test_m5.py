import pytest

pytestmark = pytest.mark.skip(reason="M5 pas encore implémenté")


def test_m5_resout_sur_mini(db_mini):
    from modules.m5_routage.model import M5Routage
    r = M5Routage(db_mini, "test").executer()
    assert r.ok, r.message
