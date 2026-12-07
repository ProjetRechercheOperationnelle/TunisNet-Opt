import pandas as pd
import pytest

from modules.m1_antennes.model import M1Antennes
from modules.m2_frequences.model import M2Frequences
from modules.m6_energie.model import M6Energie
from modules.m7_maintenance.model import DEPOT, M7Maintenance


@pytest.fixture
def db_m6(db_mini):
    """Jeu mini avec M1, M2 et M6 résolus sur le scénario « test »."""
    for module in (M1Antennes, M2Frequences, M6Energie):
        r = module(db_mini, "test").executer()
        assert r.ok, r.message
    return db_mini


def _resoudre(db, scenario="test", **params):
    module = M7Maintenance(db, scenario, params)
    return module, module.executer()


def test_m7_resout_sur_mini(db_m6):
    _, r = _resoudre(db_m6)
    assert r.ok, r.message


def test_m7_tournee_valide(db_m6):
    module, r = _resoudre(db_m6)
    assert r.ok, r.message
    out = db_m6.lire("out_m7", "test")
    visites = out[out.reporte == 0].sort_values("ordre")
    assert list(visites.ordre) == list(range(1, len(visites) + 1))
    assert visites.site_id.is_unique
    assert len(visites) == sum(module.y[i].X > 0.5 for i in module.Vp)  # pas de sous-tour (MTZ)
    assert set(module.O) <= set(visites.site_id)  # sites en alarme visités
    tmax = db_m6.parametres()["tmax_h"]
    assert module.heure_retour - module.heure_depart <= tmax + 1e-6
    # heures d'arrivée : trajet + intervention précédente
    prec, heure = DEPOT, module.heure_depart
    for v in visites.itertuples():
        heure += module.t[prec, v.site_id]
        assert v.heure_arrivee == pytest.approx(heure, abs=1e-3)
        heure += module.detail.duree_h[v.site_id]
        prec = v.site_id


def test_m7_priorites_des_autres_modules(db_m6):
    p = db_m6.parametres()
    module, r = _resoudre(db_m6)
    assert r.ok, r.message
    d = module.detail
    attendu = d.priorite_base + p["a1_abonnes"] * d.abonnes / 1000 + p["a3_energie"] * d.stress_batterie
    assert d.priorite.values == pytest.approx(attendu.values)
    assert (d.stress_batterie > 0).all()  # M6 a été lu
    assert not module.source_m4 and d.non_protegeable.sum() == 0  # M4 absent : terme nul

    site = d.index[0]  # un site non protégeable (M4) gagne a2 points
    db_m6.ecrire_sortie("out_m4", pd.DataFrame([{"type": "coupure", "coupure_link_id": "L01", "site_id": site,
                                                  "non_protege_mbps": 100.0}]), "test")
    module2, r2 = _resoudre(db_m6)
    assert r2.ok, r2.message
    assert module2.detail.priorite[site] == pytest.approx(d.priorite[site] + p["a2_non_protegeable"])


def test_m7_obligatoire_reporte_si_la_journee_est_trop_courte(db_m6):
    module, r = _resoudre(db_m6, tmax_h=0.5)
    assert r.ok, r.message
    assert module.O and module.reportes_forces == module.O
    assert "reporté" in r.message
    out = db_m6.lire("out_m7", "test")
    assert out.set_index("site_id").reporte[module.O].eq(1).all()


def test_m7_site_en_panne_obligatoire(db_mini):
    assert M1Antennes(db_mini, "S0").executer().ok
    ref = db_mini.lire("out_m1", "S0")
    panne = ref[(ref.type == "site") & (ref.ouvert == 1)].site_id.iloc[0]
    r1 = M1Antennes(db_mini, "D1", {"mode": "exploitation", "base_scenario_id": "S0",
                                     "sites_en_panne": [panne]}).executer()
    assert r1.ok, r1.message
    module, r = _resoudre(db_mini, "D1", base_scenario_id="S0")
    assert r.ok, r.message
    assert module.pannes == [panne] and panne in module.O
    assert module.detail.abonnes[panne] > 0  # abonnés de référence du site en panne
    assert panne in module.ordre


def test_m7_panne_lit_m4_du_scenario_de_base(db_mini):
    assert M1Antennes(db_mini, "S0").executer().ok
    ref = db_mini.lire("out_m1", "S0")
    ouverts = ref[(ref.type == "site") & (ref.ouvert == 1)].site_id
    panne, vulnerable = ouverts.iloc[0], ouverts.iloc[1]
    db_mini.ecrire_sortie("out_m4", pd.DataFrame([{"type": "coupure", "coupure_link_id": "L01",
                                                   "site_id": vulnerable, "non_protege_mbps": 100.0}]), "S0")
    assert M1Antennes(db_mini, "D1", {"mode": "exploitation", "base_scenario_id": "S0",
                                      "sites_en_panne": [panne]}).executer().ok
    module, r = _resoudre(db_mini, "D1", base_scenario_id="S0")
    assert r.ok, r.message
    assert module.source_m4  # M4 lu dans S0, le scénario D1 n'en a pas
    assert module.detail.non_protegeable[vulnerable] == 1


def test_m7_sans_m1_donne_une_erreur_claire(db_mini):
    r = M7Maintenance(db_mini, "inconnu").executer()
    assert r.statut == "erreur"
    assert "lancer M1" in r.message
