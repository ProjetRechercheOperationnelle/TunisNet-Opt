import pandas as pd
import pytest

from modules.m1_antennes.model import M1Antennes
from modules.m2_frequences.model import M2Frequences
from modules.m3_backbone.model import M3Backbone
from modules.m5_routage.model import M5Routage


@pytest.fixture
def db_m3(db_mini):
    """Jeu mini avec M1, M2 et M3 résolus sur le scénario « test »."""
    for module in (M1Antennes, M2Frequences, M3Backbone):
        r = module(db_mini, "test").executer()
        assert r.ok, r.message
    return db_mini


def _resoudre(db, scenario="test", **params):
    module = M5Routage(db, scenario, params)
    return module, module.executer()


def test_m5_resout_sur_mini(db_m3):
    _, r = _resoudre(db_m3)
    assert r.ok, r.message


def test_m5_capacites_et_ecretage(db_m3):
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    for h in module.H:
        for l in module.L:
            assert module.flux_lien(l, h) <= module.cap[l] + 1e-4
        for i in module.sites:
            servi = sum(module.d[i, q, h] - module.v[i, q, h].X for q in module.Q)
            assert servi <= module.rad[i] + 1e-4
            for q in module.Q:
                assert -1e-6 <= module.v[i, q, h].X <= module.d[i, q, h] + 1e-6


def test_m5_tout_le_trafic_servi_sort_par_le_coeur(db_m3):
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    for h in module.H:
        sortie = sum(module.s[n, i, q, h].X for n in module.Nc for i in module.sites for q in module.Q)
        servi = sum(module.d[i, q, h] - module.v[i, q, h].X for i in module.sites for q in module.Q)
        assert sortie == pytest.approx(servi, abs=1e-4)
        for n in module.Nc:
            assert sum(module.s[n, i, q, h].X for i in module.sites for q in module.Q) <= module.G[n] + 1e-4


def test_m5_latence_du_critique(db_m3):
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    for i in module.sites:
        for h in module.H:
            lat = module.latence(i, h)
            assert lat is None or lat <= module.Lmax + 1e-6


def test_m5_duales_ecrites_et_de_bon_signe(db_m3):
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    out = db_m3.lire("out_m5", "test")
    liens, sites = out[out.type == "lien"], out[out.type == "site"]
    assert len(liens) == len(module.L) * len(module.H)
    assert len(sites) == len(module.sites) * len(module.Q) * len(module.H)
    # maximisation : une capacité en plus ne fait jamais baisser le revenu
    assert (liens.pi >= -1e-9).all() and (sites.nu >= -1e-9).all()
    assert (sites[sites.classe == "crit"].mu >= -1e-9).all()
    # écarts complémentaires : π > 0 seulement sur un lien saturé
    sat = liens[liens.pi > 1e-6]
    assert (sat.capa_residuelle <= 1e-3).all()


def test_m5_radio_reduite_donne_nu_positif(db_m3):
    m2 = db_m3.lire("out_m2", "test")
    m2.loc[m2.type == "site", "capa_radio_mbps"] *= 0.3
    db_m3.ecrire_sortie("out_m2", m2.drop(columns="scenario_id"), "test")
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    assert any(module.c_radio[i, h].Pi > 1e-6 for i in module.sites for h in module.H)
    # on écrête d'abord le best effort, moins rentable
    assert sum(module.v[i, "be", h].X for i in module.sites for h in module.H) > 0


def test_m5_lien_coupe_retire_du_reseau(db_m3):
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    lien = max(module.L, key=lambda l: module.flux_lien(l, module.H[-1]))
    module2, r2 = _resoudre(db_m3, liens_coupes=[lien])
    assert r2.ok, r2.message
    assert lien not in module2.L and module2.coupes == [lien]
    assert module2.model.ObjVal <= module.model.ObjVal + 1e-6


def test_m5_utilise_les_secours_de_m4(db_m3):
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    cand = db_m3.lire("liens_candidats")
    noeuds = set(module.N)
    libre = cand[cand.u.isin(noeuds) & cand.v.isin(noeuds) & ~cand.link_id.isin(module.L)].link_id.iloc[0]
    db_m3.ecrire_sortie("out_m4", pd.DataFrame([{"type": "lien", "link_id": libre, "secours_construit": 1,
                                                 "capa_ajoutee_gbps": 5.0}]), "test")
    module2, r2 = _resoudre(db_m3)
    assert r2.ok, r2.message
    assert libre in module2.L and module2.cap[libre] == pytest.approx(5000.0)


def test_m5_panne_lit_le_reseau_du_scenario_de_base(db_m3):
    r1 = M1Antennes(db_m3, "D2", {"mode": "exploitation", "base_scenario_id": "test"}).executer()
    assert r1.ok, r1.message
    module, r = _resoudre(db_m3, "D2", base_scenario_id="test")
    assert r.ok, r.message
    assert module.L and module.rad


def test_m5_sans_m3_donne_une_erreur_claire(db_mini):
    assert M1Antennes(db_mini, "test").executer().ok
    _, r = _resoudre(db_mini)
    assert r.statut == "erreur"
    assert "lancer M3" in r.message
