import pytest

pytestmark = pytest.mark.skip(reason="M7 pas encore implémenté")


def test_m7_resout_sur_mini(db_mini):
    from modules.m7_maintenance.model import M7Maintenance
    r = M7Maintenance(db_mini, "test").executer()
    assert r.ok, r.message
