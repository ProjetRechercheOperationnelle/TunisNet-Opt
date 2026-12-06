"""Base SQLite commune : schéma, connexion, lecture et écriture.

Règles :
- les tables d'entrée sont remplies par core/loader.py à partir de data/raw/ ;
- chaque table de sortie porte un `scenario_id` ; écrire les sorties d'un scénario
  remplace les lignes de ce scénario uniquement ;
- toute modification du schéma passe par le Membre 2 (intégrateur).
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

from core.config import chemin

# ---------------------------------------------------------------------------
# Tables d'entrée (12)
# ---------------------------------------------------------------------------
SCHEMA_ENTREES = """
CREATE TABLE IF NOT EXISTS sites_candidats (
    site_id TEXT PRIMARY KEY, lat REAL NOT NULL, lon REAL NOT NULL,
    cout_install REAL NOT NULL, capa_users INTEGER NOT NULL, capa_mbps REAL NOT NULL,
    portee_km REAL NOT NULL, existant INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS zones_demande (
    zone_id TEXT PRIMARY KEY, delegation TEXT, lat REAL NOT NULL, lon REAL NOT NULL,
    nb_users INTEGER NOT NULL, debit_mbps_user REAL NOT NULL, sensible INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS canaux (
    canal_id INTEGER PRIMARY KEY, cout_activation REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS noeuds_backbone (
    node_id TEXT PRIMARY KEY, type TEXT NOT NULL CHECK (type IN ('coeur','agregation','passerelle')),
    lat REAL NOT NULL, lon REAL NOT NULL, capa_sortie_gbps REAL
);
CREATE TABLE IF NOT EXISTS liens_candidats (
    link_id TEXT PRIMARY KEY, u TEXT NOT NULL, v TEXT NOT NULL, longueur_km REAL NOT NULL,
    cout_fixe REAL NOT NULL, cout_capa REAL NOT NULL, capa_max_gbps REAL NOT NULL, latence_ms REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS periodes (
    t INTEGER PRIMARY KEY, libelle TEXT, croissance REAL NOT NULL, actualisation REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS creneaux (
    h INTEGER PRIMARY KEY, libelle TEXT, duree_h REAL NOT NULL, facteur_horaire REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS classes_trafic (
    classe TEXT PRIMARY KEY CHECK (classe IN ('crit','be')), part_trafic REAL NOT NULL,
    revenu_mbps REAL NOT NULL, latence_max_ms REAL
);
CREATE TABLE IF NOT EXISTS energie_sites (
    site_id TEXT PRIMARY KEY, p0_kw REAL NOT NULL, p_canal_kw REAL NOT NULL, p_trafic_kw REAL NOT NULL,
    batt_max_kwh REAL NOT NULL, reserve_kwh REAL NOT NULL, batt_init_kwh REAL NOT NULL,
    p_charge_kw REAL NOT NULL, p_decharge_kw REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS tarifs_energie (
    h INTEGER PRIMARY KEY, prix_dt_kwh REAL NOT NULL, dispo_reseau INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS maintenance_sites (
    site_id TEXT PRIMARY KEY, duree_intervention_h REAL NOT NULL, priorite_base REAL NOT NULL,
    en_alarme INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS parametres (
    cle TEXT PRIMARY KEY, valeur TEXT NOT NULL
);
"""

# ---------------------------------------------------------------------------
# Tables de sortie : une par module + demande commune + journal + scénarios
# `type` distingue les lignes quand un module produit deux sortes de résultats.
# ---------------------------------------------------------------------------
SCHEMA_SORTIES = """
CREATE TABLE IF NOT EXISTS out_m1 (
    scenario_id TEXT NOT NULL, type TEXT NOT NULL CHECK (type IN ('site','zone')),
    site_id TEXT, zone_id TEXT, ouvert INTEGER, abonnes REAL, demande_mbps REAL, taux_charge REAL
);
CREATE TABLE IF NOT EXISTS demande (
    scenario_id TEXT NOT NULL, site_id TEXT NOT NULL, demande_mbps REAL NOT NULL,
    PRIMARY KEY (scenario_id, site_id)
);
CREATE TABLE IF NOT EXISTS out_m2 (
    scenario_id TEXT NOT NULL, type TEXT NOT NULL CHECK (type IN ('canal','site')),
    site_id TEXT NOT NULL, canal_id INTEGER, nb_canaux INTEGER, capa_radio_mbps REAL
);
CREATE TABLE IF NOT EXISTS out_m3 (
    scenario_id TEXT NOT NULL, link_id TEXT NOT NULL, t INTEGER NOT NULL,
    actif INTEGER NOT NULL, capacite_gbps REAL NOT NULL, flux_gbps REAL
);
CREATE TABLE IF NOT EXISTS out_m4 (
    scenario_id TEXT NOT NULL, type TEXT NOT NULL CHECK (type IN ('lien','coupure')),
    link_id TEXT, secours_construit INTEGER, capa_ajoutee_gbps REAL,
    coupure_link_id TEXT, site_id TEXT, non_protege_mbps REAL
);
CREATE TABLE IF NOT EXISTS out_m5 (
    scenario_id TEXT NOT NULL, type TEXT NOT NULL CHECK (type IN ('lien','site')),
    h INTEGER NOT NULL, link_id TEXT, site_id TEXT, classe TEXT,
    flux_mbps REAL, taux_charge REAL, capa_residuelle REAL,
    servi_mbps REAL, ecrete_mbps REAL,
    pi REAL, nu REAL, mu REAL, sa_rhs_low REAL, sa_rhs_up REAL
);
CREATE TABLE IF NOT EXISTS out_m6 (
    scenario_id TEXT NOT NULL, site_id TEXT NOT NULL, h INTEGER NOT NULL,
    achat_kwh REAL, charge_kwh REAL, decharge_kwh REAL, stock_kwh REAL, non_fourni_kwh REAL,
    lambda REAL, duale_batt REAL
);
CREATE TABLE IF NOT EXISTS out_m7 (
    scenario_id TEXT NOT NULL, ordre INTEGER, site_id TEXT NOT NULL,
    heure_arrivee REAL, priorite REAL, reporte INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT, scenario_id TEXT NOT NULL, module TEXT NOT NULL,
    statut TEXT NOT NULL, objectif REAL, gap REAL, temps_s REAL, message TEXT, kpi_json TEXT,
    horodatage TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scenarios (
    scenario_id TEXT PRIMARY KEY, type TEXT NOT NULL CHECK (type IN ('reference','planification','panne')),
    description TEXT, modifs_json TEXT, base_scenario_id TEXT
);
"""

TABLES_ENTREE = [
    "sites_candidats", "zones_demande", "canaux", "noeuds_backbone", "liens_candidats",
    "periodes", "creneaux", "classes_trafic", "energie_sites", "tarifs_energie",
    "maintenance_sites", "parametres",
]
TABLES_SORTIE = ["out_m1", "demande", "out_m2", "out_m3", "out_m4", "out_m5", "out_m6", "out_m7"]
TABLES_SYSTEME = ["runs", "scenarios"]


class Database:
    """Accès unique à la base. Les modules ne font jamais de SQL ailleurs qu'ici."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else chemin("db")
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def connexion(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def init(self) -> None:
        with self.connexion() as con:
            con.executescript(SCHEMA_ENTREES + SCHEMA_SORTIES)

    def tables(self) -> list[str]:
        with self.connexion() as con:
            rows = con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        return sorted(r[0] for r in rows if not r[0].startswith("sqlite_"))

    # --- lecture -----------------------------------------------------------
    def lire(self, table: str, scenario_id: str | None = None) -> pd.DataFrame:
        """Lit une table ; filtre sur scenario_id pour les tables de sortie."""
        with self.connexion() as con:
            if scenario_id is None:
                return pd.read_sql(f"SELECT * FROM {table}", con)
            return pd.read_sql(f"SELECT * FROM {table} WHERE scenario_id = ?", con,
                               params=(scenario_id,))

    def parametres(self) -> dict[str, float | str]:
        """Table `parametres` sous forme de dict ; les valeurs numériques sont converties."""
        df = self.lire("parametres")
        out: dict[str, float | str] = {}
        for cle, val in zip(df["cle"], df["valeur"]):
            try:
                out[cle] = float(val)
            except (TypeError, ValueError):
                out[cle] = val
        return out

    # --- écriture ----------------------------------------------------------
    def remplacer_entree(self, table: str, df: pd.DataFrame) -> None:
        """Remplace le contenu d'une table d'entrée (schéma conservé)."""
        with self.connexion() as con:
            con.execute(f"DELETE FROM {table}")
            df.to_sql(table, con, if_exists="append", index=False)

    def ecrire_sortie(self, table: str, df: pd.DataFrame, scenario_id: str) -> None:
        """Remplace les lignes de `scenario_id` dans une table de sortie."""
        df = df.copy()
        df["scenario_id"] = scenario_id
        with self.connexion() as con:
            con.execute(f"DELETE FROM {table} WHERE scenario_id = ?", (scenario_id,))
            df.to_sql(table, con, if_exists="append", index=False)

    def journaliser(self, scenario_id: str, module: str, statut: str, objectif=None, gap=None,
                    temps_s=None, message: str = "", kpis: list[dict] | None = None) -> None:
        with self.connexion() as con:
            con.execute(
                "INSERT INTO runs (scenario_id, module, statut, objectif, gap, temps_s, message, "
                "kpi_json, horodatage) VALUES (?,?,?,?,?,?,?,?,?)",
                (scenario_id, module, statut, objectif, gap, temps_s, message,
                 json.dumps(kpis or [], ensure_ascii=False), datetime.now().isoformat(timespec="seconds")),
            )


def init_db(path: str | Path | None = None) -> Database:
    db = Database(path)
    db.init()
    return db
