import pytest

pytestmark = pytest.mark.skip(reason="M3 pas encore implémenté")


def test_m3_resout_sur_mini(db_mini):
    from modules.m3_backbone.model import M3Backbone
    r = M3Backbone(db_mini, "test").executer()
    assert r.ok, r.message
