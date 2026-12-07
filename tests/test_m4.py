import pytest

from modules.m1_antennes.model import M1Antennes
from modules.m3_backbone.model import M3Backbone
from modules.m4_securisation.model import M4Securisation


@pytest.fixture
def db_m3(db_mini):
    """Jeu mini avec M1 puis M3 résolus sur le scénario « test »."""
    for module in (M1Antennes, M3Backbone):
        r = module(db_mini, "test").executer()
        assert r.ok, r.message
    return db_mini


def _resoudre(db, **params):
    module = M4Securisation(db, "test", params)
    return module, module.executer()


def test_m4_resout_sur_mini(db_m3):
    _, r = _resoudre(db_m3)
    assert r.ok, r.message


def test_m4_sortie_et_plafonds(db_m3):
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    out = db_m3.lire("out_m4", "test")
    liens = out[out.type == "lien"].set_index("link_id")
    assert set(liens.index) == set(module.L)
    U = module.liens.capa_max_gbps
    for l in module.L:
        assert module.x[l] + liens.capa_ajoutee_gbps[l] <= U[l] + 1e-6
    for l in module.L1:  # pas de capacité sur un secours non construit
        assert liens.capa_ajoutee_gbps[l] <= 1e-6 or liens.secours_construit[l] == 1
    assert liens.secours_construit.reindex(module.L0).isna().all()
    coupures = out[out.type == "coupure"]
    assert len(coupures) == len(module.Phi) * len(module.sites)
    assert (coupures.non_protege_mbps >= -1e-6).all()


def test_m4_flux_de_secours_valide(db_m3):
    """Pour chaque coupure : le lien coupé ne porte rien, les capacités sont respectées
    et tout le trafic protégé (moins m) sort par le cœur."""
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    for phi in module.Phi:
        assert all(a[0] != phi for a, p in module.g if p == phi)
        for l in module.L:
            if l == phi:
                continue
            u, v = module.liens.u[l], module.liens.v[l]
            flux = module.g[(l, u, v), phi].X + module.g[(l, v, u), phi].X
            assert flux <= module.x[l] + module.e[l].X + 1e-6
        sortie = sum(module.s[n, phi].X for n in module.Nc)
        attendu = sum(module.prot[i] - module.m[i, phi].X for i in module.sites)
        assert sortie == pytest.approx(attendu, abs=1e-5)


def test_m4_ameliore_le_reseau_de_m3(db_m3):
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    apres, avant = module.non_protege(), module.avant_securisation()
    assert apres.values.sum() <= avant.values.sum() + 1e-6
    # le coût total ne dépasse jamais la pénalité payée sans aucun secours
    assert module.model.ObjVal <= module.M * avant.values.sum() + 1e-3


def test_m4_sites_sensibles_proteges(db_m3):
    module, r = _resoudre(db_m3)
    assert r.ok, r.message
    for i, phi in module.obligatoires:
        assert module.m[i, phi].X <= 1e-6, f"{i} non protégé pendant la coupure de {phi}"


def test_m4_penalite_forte_protege_tout_ce_qui_peut_l_etre(db_m3):
    module, r = _resoudre(db_m3, penalite_non_protege=1e9)
    assert r.ok, r.message
    for phi in module.Phi:
        relies = module.atteignables(phi)
        for i in module.sites:
            if i in relies:
                assert module.m[i, phi].X <= 1e-6


def test_m4_penalite_nulle_ne_secourt_que_les_sensibles(db_m3):
    module, r = _resoudre(db_m3, penalite_non_protege=0)
    assert r.ok, r.message
    assert module.penalite.getValue() == pytest.approx(0)
    if not module.obligatoires:  # sans site sensible, aucun secours ne vaut son prix
        assert module.construits() == []
        assert module.model.ObjVal == pytest.approx(0, abs=1e-6)


def test_m4_sans_m3_donne_une_erreur_claire(db_mini):
    assert M1Antennes(db_mini, "test").executer().ok
    _, r = _resoudre(db_mini)
    assert r.statut == "erreur"
    assert "lancer M3" in r.message


def test_m4_sensible_sans_capacite_est_explique(db_m3):
    module, _ = _resoudre(db_m3)
    if not module.obligatoires:
        pytest.skip("Aucun site sensible dans le jeu mini")
    noeuds = db_m3.lire("noeuds_backbone")
    noeuds.loc[noeuds.type == "coeur", "capa_sortie_gbps"] = 0.01
    db_m3.remplacer_entree("noeuds_backbone", noeuds)
    _, r = _resoudre(db_m3)
    assert r.statut == "infaisable"
    assert "sites sensibles" in r.message
