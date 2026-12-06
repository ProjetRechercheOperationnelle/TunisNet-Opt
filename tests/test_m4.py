import pytest

pytestmark = pytest.mark.skip(reason="M4 pas encore implémenté")


def test_m4_resout_sur_mini(db_mini):
    from modules.m4_securisation.model import M4Securisation
    r = M4Securisation(db_mini, "test").executer()
    assert r.ok, r.message
