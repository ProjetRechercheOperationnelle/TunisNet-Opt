import numpy as np

from core.geo import matrice_distances
from modules.m1_antennes.model import M1Antennes


def _resoudre(db, scenario="test", **params):
    module = M1Antennes(db, scenario, params)
    return module, module.executer()


def test_m1_resout_sur_mini(db_mini):
    module, r = _resoudre(db_mini)
    assert r.ok, r.message


def test_m1_respecte_budget_capacites_et_sensibles(db_mini):
    module, r = _resoudre(db_mini)
    assert r.ok, r.message
    sites = db_mini.lire("sites_candidats").set_index("site_id")
    zones = db_mini.lire("zones_demande").set_index("zone_id")
    p = db_mini.parametres()
    out = db_mini.lire("out_m1", "test")
    s = out[out.type == "site"].set_index("site_id")
    ouverts = s.index[s.ouvert == 1]

    assert sites.cout_install[ouverts].sum() <= p["budget_dt"] + 1e-6
    assert len(ouverts) <= p["nb_sites_max"]
    assert (s.demande_mbps <= p["taux_charge_max"] * sites.capa_mbps[s.index] + 1e-6).all()
    assert (s.abonnes <= sites.capa_users[s.index] + 1e-6).all()
    assert set(sites.index[sites.existant == 1]) <= set(ouverts)

    z = out[out.type == "zone"].set_index("zone_id")
    D = matrice_distances(zones.lat, zones.lon, sites.lat[ouverts], sites.lon[ouverts])
    portee = sites.portee_km[ouverts].to_numpy()
    for j in zones.index[zones.sensible == 1]:
        assert z.site_id[j] is not None
        assert (D[zones.index.get_loc(j)] <= portee).sum() >= 2


def test_m1_ecrit_la_demande_commune(db_mini):
    _resoudre(db_mini)
    dem = db_mini.lire("demande", "test")
    out = db_mini.lire("out_m1", "test")
    assert set(dem.site_id) == set(out[(out.type == "site") & (out.ouvert == 1)].site_id)
    zones = out[out.type == "zone"]
    servie = zones.site_id.notna()
    assert np.isclose(dem.demande_mbps.sum(), zones.demande_mbps[servie].sum(), rtol=1e-3)


def test_m1_relaxation_borne_la_solution_entiere(db_mini):
    module, r = _resoudre(db_mini)
    assert r.ok, r.message
    pl = module.relaxation()
    assert pl["objectif_pl"] <= r.objectif + 1e-6
    k = {x["nom"]: x["valeur"] for x in module.kpis()}
    assert k["Couverture borne PL"] >= k["Taux de couverture"] - 0.1
    assert k["Écart d'intégralité"] >= -1e-6


def test_m1_budget_trop_faible_est_explique(db_mini):
    _, r = _resoudre(db_mini, budget_dt=1000)
    assert r.statut == "infaisable"
    assert "budget" in r.message


def test_m1_mode_exploitation_retire_le_site_en_panne(db_mini):
    _resoudre(db_mini, scenario="ref")
    ref = db_mini.lire("out_m1", "ref")
    ouverts = sorted(ref[(ref.type == "site") & (ref.ouvert == 1)].site_id)
    panne = ouverts[0]
    _, r = _resoudre(db_mini, scenario="D1", mode="exploitation", base_scenario_id="ref",
                     sites_en_panne=[panne])
    assert r.ok, r.message
    out = db_mini.lire("out_m1", "D1")
    nouveaux = sorted(out[(out.type == "site") & (out.ouvert == 1)].site_id)
    assert nouveaux == [i for i in ouverts if i != panne]
