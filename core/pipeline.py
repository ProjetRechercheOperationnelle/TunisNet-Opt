"""Enchaînement des modules et règles d'infaisabilité.

Responsable : Membre 2.

Deux modes :
- "complete"     : planification, M1 -> M2 -> M3 -> M4 -> M5 -> M6 -> M7
- "exploitation" : réseau gelé (scénarios de panne), M1 (mode exploitation) -> M5 -> M6 -> M7

Règles : un module principal (M1, M2, M3, M5) qui échoue arrête la chaîne ;
un module complémentaire (M4, M6, M7) qui échoue donne un avertissement et la chaîne continue.
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

from core.base_module import OptimModule, Resultat
from core.config import settings
from core.db import Database
from core.duales import duales_utiles

ORDRE = {
    "complete": ["M1", "M2", "M3", "M4", "M5", "M6", "M7"],
    "exploitation": ["M1", "M5", "M6", "M7"],
}


def registre() -> dict[str, type[OptimModule]]:
    """Import paresseux : un module en cours de dev ne casse pas l'import des autres."""
    from modules.m1_antennes.model import M1Antennes
    from modules.m2_frequences.model import M2Frequences
    from modules.m3_backbone.model import M3Backbone
    from modules.m4_securisation.model import M4Securisation
    from modules.m5_routage.model import M5Routage
    from modules.m6_energie.model import M6Energie
    from modules.m7_maintenance.model import M7Maintenance
    return {c.nom: c for c in (M1Antennes, M2Frequences, M3Backbone, M4Securisation,
                               M5Routage, M6Energie, M7Maintenance)}


def executer_chaine(db: Database, scenario_id: str, mode: str = "complete",
                    params: dict[str, dict] | None = None,
                    progression: Callable[[str, Resultat], None] | None = None) -> list[Resultat]:
    params = params or {}
    if mode == "exploitation":
        params.setdefault("M1", {})["mode"] = "exploitation"
    classes = registre()
    resultats: list[Resultat] = []
    for nom in ORDRE[mode]:
        module = classes[nom](db, scenario_id, params.get(nom))
        r = module.executer()
        resultats.append(r)
        if progression:
            progression(nom, r)
        if not r.ok and module.principal:
            break  # arrêt de la chaîne, le message est dans `runs`
    return resultats


def _cout_reel_m3(m3, k_origine: dict[str, float]) -> float:
    """Coût actualisé de la solution de M3 recalculé avec les k_l d'origine (sans la correction)."""
    T = m3.T
    capa = 0.0
    for l in m3.L:
        for i, t in enumerate(T):
            dx = m3.x[l, t].X - (m3.x[l, T[i - 1]].X if i > 0 else 0.0)
            capa += m3.beta[t] * k_origine[l] * dx
    return m3.cout_fixe.getValue() + capa + m3.cout_expl.getValue()


def retroaction_m5_m3(db: Database, scenario_id: str, params: dict[str, dict] | None = None,
                      iterations: int | None = None, jours: float | None = None,
                      historique: list[dict] | None = None,
                      progression: Callable[[str, Resultat], None] | None = None) -> list[Resultat]:
    """Rétroaction M5 -> M3 (Membres 3 et 5), à lancer après la chaîne complète du scénario.

    π_lh (duale fibre de M5) est le revenu gagné par Mbps de capacité en plus sur le lien l au
    créneau h d'une journée type. Un Gbps en plus vaut donc 1000 · Σ_h π_lh DT par jour, soit
    V_l = 1000 · jours · Σ_h π_lh sur l'horizon de valorisation. À chaque itération, le coût de
    capacité de M3 devient k_l <- k_l - V_l sur les liens saturés, puis M3, M4 et M5 sont relancés.
    Un k_l négatif signifie « cette capacité se rembourse » : M3 l'installe jusqu'à U_l.
    Arrêt quand plus aucun lien n'est saturé (π = 0) ou après `iterations` (settings:
    retroaction.iterations_max). `historique` reçoit une ligne par itération (0 = état initial)
    avec le coût réel de M3 (k d'origine), l'objectif de M5 et les liens corrigés.
    """
    from modules.m3_backbone.model import M3Backbone

    conf = settings()["retroaction"]
    n = int(iterations if iterations is not None else conf["iterations_max"])
    jours = float(jours if jours is not None else conf.get("jours_valorisation", 365))
    params = {k: dict(v) for k, v in (params or {}).items()}
    historique = historique if historique is not None else []

    out5 = db.lire("out_m5", scenario_id)
    if out5.empty or db.lire("out_m3", scenario_id).empty:
        raise ValueError(f"Rétroaction : lancer d'abord la chaîne complète du scénario « {scenario_id} » "
                         "(M3 et M5 résolus).")
    k_origine = db.lire("liens_candidats").set_index("link_id").cout_capa.astype(float).to_dict()
    k_origine |= {l: float(v) for l, v in params.get("M3", {}).get("cout_capa", {}).items()}
    k = dict(k_origine)

    def _objectif(nom: str) -> float | None:
        runs = db.lire("runs", scenario_id)
        runs = runs[(runs.module == nom) & runs.statut.isin(["optimal", "limite_temps_solution"])]
        return None if runs.empty else float(runs.sort_values("run_id").objectif.iloc[-1])

    def _satures(out: pd.DataFrame) -> pd.Series:
        """Σ_h π_lh des liens vraiment limitants. Une duale π > 0 n'est la valeur d'une capacité
        EN PLUS que si sa plage de validité monte au-dessus de la capacité actuelle (SARHSUp > cap) ;
        sinon la solution est dégénérée (lien juste plein, rien n'est écrêté à cause de lui) et
        ajouter de la capacité ne rapporte rien."""
        liens = out[out.type == "lien"]
        utiles = duales_utiles(liens, liens.flux_mbps + liens.capa_residuelle)
        pi = utiles.groupby("link_id").pi.sum()
        return pi[pi > 1e-9]

    historique.append({"iteration": 0, "cout_m3_reel": _objectif("M3"), "objectif_m5": _objectif("M5"),
                       "liens_satures": len(_satures(out5)), "liens_corriges": ""})
    classes = registre()
    resultats: list[Resultat] = []
    for it in range(1, n + 1):
        pi = _satures(out5)
        if pi.empty:
            break
        for l, s in pi.items():
            k[l] = k[l] - 1000 * jours * float(s)
        p3 = params.get("M3", {}) | {"cout_capa": dict(k)}
        m3 = None
        for nom in ("M3", "M4", "M5"):
            module = classes[nom](db, scenario_id, p3 if nom == "M3" else params.get(nom))
            r = module.executer()
            resultats.append(r)
            if progression:
                progression(f"{nom} (itération {it})", r)
            if not r.ok and module.principal:
                return resultats
            if nom == "M3":
                m3 = module
        assert isinstance(m3, M3Backbone)
        out5 = db.lire("out_m5", scenario_id)
        historique.append({"iteration": it, "cout_m3_reel": _cout_reel_m3(m3, k_origine),
                           "objectif_m5": _objectif("M5"), "liens_satures": len(_satures(out5)),
                           "liens_corriges": ", ".join(f"{l} : k = {k[l]:,.0f}".replace(",", " ")
                                                       for l in pi.index)})
    return resultats
