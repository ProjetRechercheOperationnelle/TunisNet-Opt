import pytest

from modules.m1_antennes.model import M1Antennes
from modules.m3_backbone.model import M3Backbone


@pytest.fixture
def db_m1(db_mini):
    """Jeu mini avec M1 résolu sur le scénario « test » (M3 lit sa table `demande`)."""
    r = M1Antennes(db_mini, "test").executer()
    assert r.ok, r.message
    return db_mini


def _resoudre(db, **params):
    module = M3Backbone(db, "test", params)
    return module, module.executer()


def test_m3_resout_sur_mini(db_m1):
    _, r = _resoudre(db_m1)
    assert r.ok, r.message


def test_m3_capacites_marge_et_irreversibilite(db_m1):
    module, r = _resoudre(db_m1)
    assert r.ok, r.message
    theta = db_m1.parametres()["marge_theta"]
    out = db_m1.lire("out_m3", "test")
    U = module.liens.capa_max_gbps
    assert (out.flux_gbps <= (1 - theta) * out.capacite_gbps + 1e-6).all()
    assert (out.capacite_gbps <= out.link_id.map(U) * out.actif + 1e-6).all()
    p1 = out[out.t == 1].set_index("link_id")
    p2 = out[out.t == 2].set_index("link_id")
    assert (p2.actif >= p1.actif).all() and (p2.capacite_gbps >= p1.capacite_gbps - 1e-6).all()


def test_m3_toute_la_demande_sort_par_le_coeur(db_m1):
    module, r = _resoudre(db_m1)
    assert r.ok, r.message
    for t in module.T:
        sortie = sum(module.g[n, t].X for n in module.Nc)
        assert sortie == pytest.approx(sum(module.dem[n, t] for n in module.N), rel=1e-6)
        assert all(module.g[n, t].X <= module.G[n] + 1e-6 for n in module.Nc)


def test_m3_noeud_agregation_utilise_a_deux_liens(db_m1):
    module, r = _resoudre(db_m1)
    assert r.ok, r.message
    out = db_m1.lire("out_m3", "test")
    for t in module.T:
        actifs = set(out[(out.t == t) & (out.actif == 1)].link_id)
        for n in module.Na:
            nb = len(actifs & set(module.incidents[n]))
            assert nb == 0 or nb >= 2, f"{n} en phase {t} : {nb} lien(s) actif(s)"


def test_m3_sortie_du_coeur_trop_faible_est_expliquee(db_m1):
    noeuds = db_m1.lire("noeuds_backbone")
    noeuds.loc[noeuds.type == "coeur", "capa_sortie_gbps"] = 0.1
    db_m1.remplacer_entree("noeuds_backbone", noeuds)
    _, r = _resoudre(db_m1)
    assert r.statut == "infaisable"
    assert "M3 infaisable" in r.message and "sortie des nœuds cœur" in r.message


def test_m3_site_isole_est_explique(db_m1):
    liens = db_m1.lire("liens_candidats")
    site = db_m1.lire("demande", "test").site_id.iloc[0]
    _, r = _resoudre(db_m1, liens_interdits=list(liens[(liens.u == site) | (liens.v == site)].link_id))
    assert r.statut == "infaisable"
    assert site in r.message and "aucun lien" in r.message


def test_m3_sans_m1_donne_une_erreur_claire(db_mini):
    r = M3Backbone(db_mini, "inconnu").executer()
    assert r.statut == "erreur"
    assert "lancer M1" in r.message
