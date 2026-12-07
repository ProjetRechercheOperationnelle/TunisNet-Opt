import json

import pytest

from core.scenarios import SCENARIOS_PREDEFINIS, appliquer_modifs, enregistrer, lancer_scenario, restaurer

ENTREES = ["parametres", "sites_candidats", "liens_candidats", "zones_demande", "periodes"]


def test_modifs_appliquees_puis_restaurees(db_mini):
    avant = {t: db_mini.lire(t) for t in ENTREES}
    modifs = SCENARIOS_PREDEFINIS["P1"]["modifs"] + SCENARIOS_PREDEFINIS["P3"]["modifs"]
    sauvegarde = appliquer_modifs(db_mini, "essai", modifs)

    p = db_mini.parametres()
    assert p["budget_dt"] == pytest.approx(0.7 * float(avant["parametres"].set_index("cle").valeur["budget_dt"]))
    per = db_mini.lire("periodes").set_index("t").croissance
    per0 = avant["periodes"].set_index("t").croissance
    assert per[1] == pytest.approx(per0[1]) and per[2] == pytest.approx(1.2 * per0[2])
    assert db_mini.lire("zones_demande").nb_users.sum() == pytest.approx(1.3 * avant["zones_demande"].nb_users.sum(),
                                                                         rel=0.01)
    restaurer(db_mini, sauvegarde)
    assert all(db_mini.lire(t).equals(df) for t, df in avant.items())


def test_scenario_personnalise_ne_modifie_pas_les_entrees(db_mini):
    avant = {t: db_mini.lire(t) for t in ENTREES}
    enregistrer(db_mini, "PX", "planification", "Fibre x1,3",
                [{"table": "liens_candidats", "colonne": "cout_fixe", "facteur": 1.3}])
    res = {r.module: r for r in lancer_scenario(db_mini, "PX")}
    assert all(res[m].ok for m in ("M1", "M2", "M3")), {m: r.message for m, r in res.items()}
    assert all(db_mini.lire(t).equals(df) for t, df in avant.items())
    assert not db_mini.lire("out_m3", "PX").empty


def test_echec_de_m1_arrete_la_chaine_et_restaure(db_mini):
    # sur le jeu mini, les coûts d'installation x1,3 dépassent le budget de M1
    avant = {t: db_mini.lire(t) for t in ENTREES}
    res = lancer_scenario(db_mini, "P2")
    assert [r.module for r in res] == ["M1"] and res[0].statut == "infaisable"
    assert all(db_mini.lire(t).equals(df) for t, df in avant.items())


def test_panne_d_antenne_sur_le_reseau_de_reference(db_mini):
    with pytest.raises(ValueError, match="référence"):
        lancer_scenario(db_mini, "D1")
    lancer_scenario(db_mini, "S0")
    res = lancer_scenario(db_mini, "D1")
    assert res[0].module == "M1" and res[0].ok, res[0].message
    sc = db_mini.lire("scenarios").set_index("scenario_id")
    panne = json.loads(sc.modifs_json["D1"])[0]["panne_site"]
    out = db_mini.lire("out_m1", "D1")
    assert sc.base_scenario_id["D1"] == "S0"
    assert out[(out.type == "site") & out.site_id.isin(panne)].ouvert.eq(0).all()
