import pytest

pytestmark = pytest.mark.skip(reason="M6 pas encore implémenté")


def test_m6_resout_sur_mini(db_mini):
    from modules.m6_energie.model import M6Energie
    r = M6Energie(db_mini, "test").executer()
    assert r.ok, r.message
