"""Chaîne complète et chaîne d'exploitation sur le jeu mini (core/pipeline.py)."""
from core.pipeline import executer_chaine
from core.scenarios import params_panne


def test_chaine_complete_mini(db_mini):
    assert all(r.ok for r in executer_chaine(db_mini, "test", "complete"))


def test_exploitation_mini(db_mini):
    """Réseau gelé de « ref », sans panne : la chaîne d'exploitation (M1 -> M5 -> M6 -> M7) aboutit."""
    executer_chaine(db_mini, "ref", "complete")
    params, _ = params_panne(db_mini, [], "ref")  # comme lancer_scenario pour un scénario de panne
    resultats = executer_chaine(db_mini, "panne", "exploitation", params)
    assert [r.module for r in resultats] == ["M1", "M5", "M6", "M7"]
    assert all(r.ok for r in resultats), [(r.module, r.statut, r.message) for r in resultats if not r.ok]


def test_echec_d_un_module_complementaire_ne_bloque_pas_la_chaine(db_mini, monkeypatch):
    """M4, M6 ou M7 en échec : avertissement (statut erreur), mais les modules suivants tournent et aboutissent."""
    from modules.m4_securisation.model import M4Securisation
    from modules.m6_energie.model import M6Energie

    def panne(self):
        raise RuntimeError("échec simulé")

    monkeypatch.setattr(M4Securisation, "construire", panne)
    monkeypatch.setattr(M6Energie, "construire", panne)
    resultats = {r.module: r for r in executer_chaine(db_mini, "test", "complete")}
    assert list(resultats) == ["M1", "M2", "M3", "M4", "M5", "M6", "M7"]
    assert not resultats["M4"].ok and not resultats["M6"].ok
    assert "échec simulé" in resultats["M4"].message
    assert all(resultats[m].ok for m in ("M1", "M2", "M3", "M5", "M7")), \
        [(m, r.statut, r.message) for m, r in resultats.items() if not r.ok]
