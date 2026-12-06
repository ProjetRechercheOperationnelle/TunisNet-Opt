import pandas as pd

from core.db import TABLES_ENTREE, TABLES_SORTIE, TABLES_SYSTEME


def test_init_db_cree_toutes_les_tables(db_vide):
    attendues = set(TABLES_ENTREE + TABLES_SORTIE + TABLES_SYSTEME)
    assert attendues <= set(db_vide.tables())


def test_ecriture_sortie_par_scenario(db_vide):
    db_vide.ecrire_sortie("demande", pd.DataFrame({"site_id": ["S1"], "demande_mbps": [100.0]}), "A")
    db_vide.ecrire_sortie("demande", pd.DataFrame({"site_id": ["S1"], "demande_mbps": [50.0]}), "B")
    db_vide.ecrire_sortie("demande", pd.DataFrame({"site_id": ["S1"], "demande_mbps": [80.0]}), "A")
    assert db_vide.lire("demande", "A")["demande_mbps"].tolist() == [80.0]
    assert db_vide.lire("demande", "B")["demande_mbps"].tolist() == [50.0]


def test_modules_respectent_le_contrat():
    from core.pipeline import registre
    classes = registre()
    assert sorted(classes) == [f"M{i}" for i in range(1, 8)]
    assert {n for n, c in classes.items() if c.principal} == {"M1", "M2", "M3", "M5"}
