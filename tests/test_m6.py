import pytest

from modules.m1_antennes.model import M1Antennes
from modules.m2_frequences.model import M2Frequences
from modules.m6_energie.model import M6Energie


@pytest.fixture
def db_m2(db_mini):
    """Jeu mini avec M1 et M2 résolus sur le scénario « test » (M6 lit demande et out_m2)."""
    for module in (M1Antennes, M2Frequences):
        r = module(db_mini, "test").executer()
        assert r.ok, r.message
    return db_mini


def _resoudre(db, **params):
    module = M6Energie(db, "test", params)
    return module, module.executer()


def _coupure(db):
    """Coupure de 12 h sur la délégation du premier site ouvert (sur le jeu mini, une batterie tient 8 h)."""
    m = M6Energie(db, "test")
    m.charger_entrees()
    return {"delegation": m.delegation[m.I[0]], "duree_h": 12}


def test_m6_resout_sur_mini(db_m2):
    _, r = _resoudre(db_m2)
    assert r.ok, r.message


def test_m6_bilan_et_limites_de_batterie(db_m2):
    module, r = _resoudre(db_m2)
    assert r.ok, r.message
    out = db_m2.lire("out_m6", "test")
    e = module.e
    for row in out.itertuples():
        assert row.achat_kwh + row.decharge_kwh - row.charge_kwh + row.non_fourni_kwh == pytest.approx(
            module.cons[row.site_id, row.h], abs=1e-6)
        assert e.reserve_kwh[row.site_id] - 1e-6 <= row.stock_kwh <= e.batt_max_kwh[row.site_id] + 1e-6
    assert out.non_fourni_kwh.sum() == pytest.approx(0, abs=1e-6)  # sans coupure, tout est fourni
    for i in module.I:  # journée cyclique
        assert out[(out.site_id == i) & (out.h == module.H[-1])].stock_kwh.iloc[0] >= e.batt_init_kwh[i] - 1e-6


def test_m6_objectif_et_duales(db_m2):
    module, r = _resoudre(db_m2)
    assert r.ok, r.message
    out = db_m2.lire("out_m6", "test")
    M = db_m2.parametres()["penalite_energie"]
    cout = sum(module.prix[x.h] * x.achat_kwh + M * x.non_fourni_kwh for x in out.itertuples())
    assert r.objectif == pytest.approx(cout, rel=1e-6)
    gmax = db_m2.parametres()["gmax_kw"]
    for _, x in out.iterrows():  # achat strictement entre ses bornes -> λ = prix du créneau
        if 1e-4 < x.achat_kwh < module.tau[x.h] * gmax - 1e-4:
            assert x["lambda"] == pytest.approx(module.prix[x.h], abs=1e-6)
    assert (out.duale_batt >= -1e-9).all()


def test_m6_coupure_d_electricite(db_m2):
    coupure = _coupure(db_m2)
    module, r = _resoudre(db_m2, coupure_electrique=coupure)
    assert r.ok, r.message
    assert module.sites_coupes and len(module.creneaux_coupes) == 3  # 12 h = 3 créneaux de 4 h
    out = db_m2.lire("out_m6", "test")
    coupe = out[out.site_id.isin(module.sites_coupes) & out.h.isin(module.creneaux_coupes)]
    assert coupe.achat_kwh.max() == pytest.approx(0, abs=1e-6)  # pas d'achat pendant la coupure
    assert coupe.decharge_kwh.sum() > 0  # la batterie, réserve comprise, prend le relais
    assert out.non_fourni_kwh.sum() > 0  # une batterie de ~30 kWh ne tient pas 12 h
    assert out["lambda"].max() == pytest.approx(db_m2.parametres()["penalite_energie"])
    assert out.duale_batt.max() > 1  # un kWh de batterie en plus vaut cher


def test_m6_sans_m2_donne_une_erreur_claire(db_mini):
    assert M1Antennes(db_mini, "test").executer().ok
    r = M6Energie(db_mini, "test", {"base_scenario_id": "inconnu"}).executer()
    assert r.statut == "erreur"
    assert "lancer M2" in r.message


def test_scenario_d3_touche_au_moins_un_site(db_mini):
    from core.scenarios import params_panne
    for module in (M1Antennes, M2Frequences):
        assert module(db_mini, "S0").executer().ok
    params, resolues = params_panne(db_mini, [{"coupure_electrique": {"delegation": None, "duree_h": 8}}], "S0")
    assert resolues[0]["coupure_electrique"]["delegation"]
    m = M6Energie(db_mini, "S0", {"coupure_electrique": params["M6"]["coupure_electrique"]})
    assert m.executer().ok
    assert m.sites_coupes
