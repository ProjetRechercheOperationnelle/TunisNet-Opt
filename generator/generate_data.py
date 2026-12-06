"""Générateur synthétique des données d'entrée de TunisNet-Opt.

Responsable : Membre 1.

Usage :
    python generator/generate_data.py --taille normale                  # -> data/raw/
    python generator/generate_data.py --taille mini --sortie tests/fixtures/mini

Produit les 12 fichiers attendus par core/loader.py (voir FICHIERS dans loader.py),
avec la graine fixe de config/settings.yaml. Colonnes : voir le schéma de core/db.py.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.config import RACINE, chemin, settings  # noqa: E402

# TODO Membre 1 : coordonnées réelles des délégations du Grand Tunis (lat, lon, population INS)
DELEGATIONS: dict[str, tuple[float, float, int]] = {
    # "Tunis Médina": (36.7988, 10.1700, 0),
}


def generer(taille: str, sortie: Path) -> None:
    conf = settings()["generateur"]
    dims = conf["tailles"][taille]
    rng = np.random.default_rng(conf["graine"])
    sortie.mkdir(parents=True, exist_ok=True)
    # TODO Membre 1 : produire, avec rng et dims :
    #   sites_candidats.csv, zones_demande.csv, canaux.json, noeuds_backbone.csv,
    #   liens_candidats.csv (2 à 3 liens par nœud), periodes.csv, creneaux.csv,
    #   classes_trafic.json, energie_sites.xlsx, tarifs_energie.csv,
    #   maintenance_sites.csv, parametres.xlsx
    raise NotImplementedError(f"Générateur à écrire (taille={taille}, dims={dims}, sortie={sortie})")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--taille", choices=["mini", "normale"], default=settings()["generateur"]["taille_defaut"])
    p.add_argument("--sortie", type=Path, default=None)
    a = p.parse_args()
    generer(a.taille, (RACINE / a.sortie) if a.sortie else chemin("data_raw"))


if __name__ == "__main__":
    main()
