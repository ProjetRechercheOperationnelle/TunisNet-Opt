import math

import pytest

from modules.m1_antennes.model import M1Antennes
from modules.m2_frequences.model import M2Frequences


@pytest.fixture
def db_m1(db_mini):
    """Jeu mini avec M1 résolu sur le scénario « test » (M2 lit sa table `demande`)."""
    r = M1Antennes(db_mini, "test").executer()
    assert r.ok, r.message
    return db_mini


def _resoudre(db, **params):
    module = M2Frequences(db, "test", params)
    return module, module.executer()


def test_m2_resout_sur_mini(db_m1):
    _, r = _resoudre(db_m1)
    assert r.ok, r.message


def test_m2_respecte_besoins_et_interferences_fortes(db_m1):
    module, r = _resoudre(db_m1)
    assert r.ok, r.message
    p = db_m1.parametres()
    out = db_m1.lire("out_m2", "test")
    canaux = out[out.type == "canal"].groupby("site_id").canal_id.apply(set).to_dict()
    sites = out[out.type == "site"].set_index("site_id")
    dem = db_m1.lire("demande", "test").set_index("site_id").demande_mbps
    capa_canal = p["efficacite_spectrale"] * p["largeur_canal_mhz"]

    assert set(sites.index) == set(dem.index)
    for i in dem.index:
        attendu = max(1, min(math.ceil(dem[i] / capa_canal - 1e-9), int(p["n_max_canaux"])))
        assert sites.nb_canaux[i] == attendu == len(canaux[i])
        assert sites.capa_radio_mbps[i] == pytest.approx(attendu * capa_canal)
    assert module.Eh, "le jeu mini doit contenir au moins une paire à moins de d_h"
    for i, k in module.Eh:  # ni même canal ni canaux adjacents
        assert all(abs(c - c2) >= 2 for c in canaux[i] for c2 in canaux[k])


def test_m2_conflits_moderes_comptes_dans_l_objectif(db_m1):
    module, r = _resoudre(db_m1)
    assert r.ok, r.message
    licences = sum(module.f[c] for c in module.C if module.v[c].X > 0.5)
    penalite = sum(module.g[i, k] for i, k, _ in module.conflits())
    assert r.objectif == pytest.approx(licences + penalite, rel=1e-6)


def test_m2_spectre_trop_serre_est_explique(db_m1):
    _, r = _resoudre(db_m1, nb_canaux_dispo=3)
    assert r.statut == "infaisable"
    assert "M2 infaisable" in r.message and "canaux" in r.message


def test_m2_sans_m1_donne_une_erreur_claire(db_mini):
    r = M2Frequences(db_mini, "inconnu").executer()
    assert r.statut == "erreur"
    assert "lancer M1" in r.message
