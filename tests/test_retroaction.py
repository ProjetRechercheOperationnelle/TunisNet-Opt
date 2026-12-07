"""Rétroaction M5 -> M3 (core/pipeline.py)."""
import pytest

from core.pipeline import retroaction_m5_m3
from modules.m1_antennes.model import M1Antennes
from modules.m2_frequences.model import M2Frequences
from modules.m3_backbone.model import M3Backbone
from modules.m5_routage.model import M5Routage


@pytest.fixture
def db_m5(db_mini):
    """Jeu mini avec M1, M2, M3 et M5 résolus sur le scénario « test »."""
    for module in (M1Antennes, M2Frequences, M3Backbone, M5Routage):
        r = module(db_mini, "test").executer()
        assert r.ok, r.message
    return db_mini


def _injecter_pi(db, pi: float, marge_haut: float) -> str:
    """Donne à un lien actif une duale π à chaque créneau, avec une plage SARHSUp = cap + marge_haut."""
    out = db.lire("out_m5", "test")
    liens = out[out.type == "lien"]
    lien = liens.sort_values("taux_charge").link_id.iloc[-1]
    sel = (out.type == "lien") & (out.link_id == lien)
    out.loc[sel, "pi"] = pi
    out.loc[sel, "sa_rhs_up"] = out.loc[sel, "flux_mbps"] + out.loc[sel, "capa_residuelle"] + marge_haut
    db.ecrire_sortie("out_m5", out.drop(columns="scenario_id"), "test")
    return lien


def test_retroaction_sans_lien_sature_ne_relance_rien(db_m5):
    out = db_m5.lire("out_m5", "test")
    out.loc[out.type == "lien", "pi"] = 0.0
    db_m5.ecrire_sortie("out_m5", out.drop(columns="scenario_id"), "test")
    historique = []
    assert retroaction_m5_m3(db_m5, "test", historique=historique) == []
    assert len(historique) == 1 and historique[0]["liens_satures"] == 0


def test_retroaction_ignore_une_duale_degeneree(db_m5):
    _injecter_pi(db_m5, 0.5, marge_haut=0.0)  # lien juste plein : la capacité en plus ne rapporte rien
    historique = []
    assert retroaction_m5_m3(db_m5, "test", historique=historique) == []
    assert historique[0]["liens_satures"] == 0


def test_retroaction_corrige_k_et_relance_m3_m4_m5(db_m5):
    lien = _injecter_pi(db_m5, 0.5, marge_haut=500.0)
    k0 = float(db_m5.lire("liens_candidats").set_index("link_id").cout_capa[lien])
    nb_h = len(db_m5.lire("creneaux"))
    historique = []
    res = retroaction_m5_m3(db_m5, "test", iterations=1, jours=10, historique=historique)
    assert [r.module for r in res] == ["M3", "M4", "M5"]
    assert res[0].ok and res[2].ok
    attendu = k0 - 1000 * 10 * 0.5 * nb_h
    assert f"{lien} : k = {attendu:,.0f}".replace(",", " ") in historique[1]["liens_corriges"]
    # k négatif : la capacité « se rembourse », M3 l'installe jusqu'au plafond sur ce lien
    out3 = db_m5.lire("out_m3", "test")
    U = db_m5.lire("liens_candidats").set_index("link_id").capa_max_gbps[lien]
    der = out3[(out3.t == out3.t.max()) & (out3.link_id == lien)].iloc[0]
    assert der.actif == 1 and der.capacite_gbps == pytest.approx(U)
    # le coût réel de M3 (k d'origine) ne peut qu'augmenter
    assert historique[1]["cout_m3_reel"] >= historique[0]["cout_m3_reel"] - 1e-6


def test_retroaction_sans_chaine_donne_une_erreur_claire(db_mini):
    with pytest.raises(ValueError, match="chaîne complète"):
        retroaction_m5_m3(db_mini, "inconnu")
