"""Extraction des valeurs duales des modules PL (M5, M6).

Responsable : Membre 5. Lit Constr.Pi, Constr.SARHSLow / SARHSUp et Var.RC après
résolution d'un modèle continu, pour les écrire dans out_m5 / out_m6.
"""
from __future__ import annotations

import gurobipy as gp
import pandas as pd


def duales_contraintes(contraintes: dict, noms_cles: list[str], nom_duale: str = "pi") -> pd.DataFrame:
    """`contraintes` : tupledict renvoyé par model.addConstrs (clé -> Constr).
    Renvoie un DataFrame avec les colonnes de clé, la duale et la plage de sensibilité."""
    lignes = []
    for cle, c in contraintes.items():
        cle = cle if isinstance(cle, tuple) else (cle,)
        lignes.append(dict(zip(noms_cles, cle)) | {
            nom_duale: c.Pi, "sa_rhs_low": c.SARHSLow, "sa_rhs_up": c.SARHSUp,
        })
    return pd.DataFrame(lignes)


def couts_reduits(variables: dict, noms_cles: list[str]) -> pd.DataFrame:
    lignes = []
    for cle, v in variables.items():
        cle = cle if isinstance(cle, tuple) else (cle,)
        lignes.append(dict(zip(noms_cles, cle)) | {"valeur": v.X, "rc": v.RC})
    return pd.DataFrame(lignes)


def verifier_pl(model: gp.Model) -> None:
    if model.IsMIP:
        raise ValueError("Les duales ne sont définies que pour un PL (utiliser model.fixed() pour un MIP).")
