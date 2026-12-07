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


def duales_utiles(lignes: pd.DataFrame, capacite: pd.Series, col: str = "pi",
                  tol_rel: float = 1e-4, tol_abs: float = 1e-2) -> pd.DataFrame:
    """Garde les lignes dont la duale `col` est vraiment la valeur d'une unité de capacité EN PLUS.

    En PL, une duale > 0 sur une contrainte juste saturée peut être dégénérée : la plage de
    validité s'arrête à la capacité actuelle (SARHSUp ≈ capacité) et ajouter de la capacité ne
    rapporte rien. On exige donc SARHSUp > capacité (avec une tolérance pour les arrondis de la base).
    `capacite` est le second membre tel que Gurobi le stocke : pour la radio de M5,
    Σ_q (d - v) <= Rad devient -Σ_q v <= Rad - Σ_q d, donc capacite = Rad - demande.
    """
    garde = (lignes[col].abs() > 1e-9) & (lignes.sa_rhs_up > capacite + capacite.abs() * tol_rel + tol_abs)
    return lignes[garde]
