"""Import des fichiers de data/raw/ (CSV, JSON, XLSX) vers les tables d'entrée SQLite.

Usage :  python -m core.loader            (dossier data/raw par défaut)
         python -m core.loader --dossier chemin/vers/fichiers

Arrêt dès l'import en cas de fichier manquant, de colonne manquante ou de valeur
négative, avec le fichier et la ligne en cause.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from core.config import chemin
from core.db import Database, init_db

# fichier source -> table
FICHIERS = {
    "sites_candidats.csv": "sites_candidats",
    "zones_demande.csv": "zones_demande",
    "canaux.json": "canaux",
    "noeuds_backbone.csv": "noeuds_backbone",
    "liens_candidats.csv": "liens_candidats",
    "periodes.csv": "periodes",
    "creneaux.csv": "creneaux",
    "classes_trafic.json": "classes_trafic",
    "energie_sites.xlsx": "energie_sites",
    "tarifs_energie.csv": "tarifs_energie",
    "maintenance_sites.csv": "maintenance_sites",
    "parametres.xlsx": "parametres",
}
# colonnes qui peuvent être négatives (coordonnées)
PEUVENT_ETRE_NEGATIVES = {"lat", "lon"}


class ErreurDonnees(ValueError):
    pass


def lire_fichier(path: Path) -> pd.DataFrame:
    if path.suffix == ".csv":
        return pd.read_csv(path)
    if path.suffix == ".json":
        return pd.read_json(path)
    if path.suffix in (".xlsx", ".xls"):
        return pd.read_excel(path)
    raise ErreurDonnees(f"{path.name} : format non pris en charge")


def colonnes_table(db: Database, table: str) -> list[str]:
    with db.connexion() as con:
        return [r[1] for r in con.execute(f"PRAGMA table_info({table})")]


def verifier(df: pd.DataFrame, colonnes: list[str], nom_fichier: str) -> pd.DataFrame:
    manquantes = [c for c in colonnes if c not in df.columns]
    if manquantes:
        raise ErreurDonnees(f"{nom_fichier} : colonne(s) manquante(s) {manquantes}")
    df = df[colonnes]
    for col in df.select_dtypes("number").columns:
        if col in PEUVENT_ETRE_NEGATIVES:
            continue
        neg = df.index[df[col] < 0]
        if len(neg):
            # +2 : ligne d'en-tête + index à partir de 0
            raise ErreurDonnees(f"{nom_fichier}, ligne {neg[0] + 2} : valeur négative dans « {col} »")
    return df


def charger(dossier: Path | None = None, db: Database | None = None,
            fichiers: dict[str, Path] | None = None) -> Database:
    """Charge tous les fichiers. `fichiers` permet de remplacer certains fichiers
    (ex. fichiers importés depuis l'IHM) : {nom_fichier: chemin}."""
    dossier = dossier or chemin("data_raw")
    db = db or init_db()
    fichiers = fichiers or {}
    for nom, table in FICHIERS.items():
        path = fichiers.get(nom, dossier / nom)
        if not path.exists():
            raise ErreurDonnees(f"Fichier manquant : {path}")
        df = verifier(lire_fichier(path), colonnes_table(db, table), nom)
        db.remplacer_entree(table, df)
    return db


def main() -> None:
    p = argparse.ArgumentParser(description="Charge data/raw/ dans la base SQLite commune.")
    p.add_argument("--dossier", type=Path, default=None)
    args = p.parse_args()
    db = charger(args.dossier)
    print(f"Base chargée : {db.path}")


if __name__ == "__main__":
    main()
