"""Générateur synthétique des données d'entrée de TunisNet-Opt.

Responsable : Membre 1.

Usage :
    python generator/generate_data.py --taille normale                  # -> data/raw/
    python generator/generate_data.py --taille mini --sortie tests/fixtures/mini

Produit les 12 fichiers attendus par core/loader.py, avec la graine fixe de
config/settings.yaml (même graine -> mêmes fichiers).

Méthode (à reprendre dans le rapport) :
1. Zones de demande : une par délégation du Grand Tunis (coordonnées approchées,
   population du recensement INS 2024) ; les plus peuplées sont découpées en plusieurs zones.
   Le jeu `mini` garde les délégations les plus proches du centre de Tunis.
2. Abonnés = population x PART_ABONNES ; débit de pointe ~0,1 Mbps par abonné.
3. Sites candidats : k-moyennes pondérées sur les zones (plus de sites là où la
   demande est forte), portée ajustée aux zones du groupe, double couverture
   garantie pour les zones sensibles.
4. Capacité radio cohérente avec M2 : capa_mbps <= n_max x efficacité x largeur.
   Un site qui a deg voisins à moins de d_h km reçoit au plus (n_total - deg) // (deg + 1)
   canaux, pour que l'allocation de fréquences de M2 reste réalisable.
5. Backbone : nœuds cœur fixes + nœuds d'agrégation (k-moyennes sur les sites),
   anneau d'agrégation + raccordement au cœur (chaque nœud a 2 à 3 liens), et
   2 liens d'accès candidats par site.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.config import RACINE, chemin, settings  # noqa: E402
from core.geo import CENTRE_TUNIS, haversine_km, matrice_distances  # noqa: E402
from generator.delegations import DELEGATIONS, DEPOT, NOEUDS_COEUR, POI_SENSIBLES  # noqa: E402

# --- Hypothèses (ordres de grandeur, justifiées dans le rapport) -------------
PART_ABONNES = 0.05            # abonnés du nouveau réseau / population (part de marché x adoption 5G)
DEBIT_USER = (0.08, 0.12)      # Mbps par abonné à l'heure de pointe
LARGEUR_CANAL_MHZ = 20
EFFICACITE = 15                # bit/s/Hz par site (3 secteurs, MIMO) -> 300 Mbps par canal
N_MAX_CANAUX = 4               # canaux max par station -> 1 200 Mbps
RHO = 0.85                     # taux de charge max (M1)
D_H_KM, D_S_KM = 3.0, 5.5      # seuils d'interférence forte / modérée (M2)
PORTEE_KM = (2.0, 6.0)         # portée min / max d'un site
FACTEUR_PORTEE = 1.8           # portée = 1,8 x rayon du groupe, et au moins jusqu'au site voisin
COUT_NOUVEAU = (250_000, 450_000)   # DT, site neuf (pylône, énergie, équipements)
COUT_EXISTANT = (60_000, 120_000)   # DT, mise à niveau d'un site existant
PART_EXISTANTS = 0.2
COUT_FIBRE_KM, COUT_FIBRE_FIXE = 25_000, 15_000   # DT
COUT_CAPA_GBPS = 4_000                            # DT par Gbps installé
CROISSANCE_T2, TAUX_ACTU, ANNEES_T2 = 1.35, 0.08, 3


def capa_canal() -> float:
    return LARGEUR_CANAL_MHZ * EFFICACITE  # Mbps


# --- Outils -----------------------------------------------------------------
def kmoyennes(points: np.ndarray, poids: np.ndarray, k: int, rng, iterations: int = 50):
    """k-moyennes pondérées (Lloyd), initialisation k-means++ pondérée."""
    centres = [points[rng.choice(len(points), p=poids / poids.sum())]]
    for _ in range(1, k):
        d2 = np.min(((points[:, None, :] - np.array(centres)[None]) ** 2).sum(-1), axis=1)
        p = d2 * poids
        centres.append(points[rng.choice(len(points), p=p / p.sum())])
    centres = np.array(centres)
    for _ in range(iterations):
        lab = np.argmin(((points[:, None, :] - centres[None]) ** 2).sum(-1), axis=1)
        for c in range(k):
            m = lab == c
            if m.any():
                centres[c] = np.average(points[m], axis=0, weights=poids[m])
    lab = np.argmin(((points[:, None, :] - centres[None]) ** 2).sum(-1), axis=1)
    return centres, lab


def decaler(lat, lon, km, rng):
    """Décalage aléatoire d'environ `km` km."""
    ang = rng.uniform(0, 2 * np.pi)
    r = km * np.sqrt(rng.uniform())
    return lat + r * np.cos(ang) / 111.0, lon + r * np.sin(ang) / (111.0 * np.cos(np.radians(lat)))


# --- 1. Zones de demande ----------------------------------------------------
def generer_zones(n_zones: int, n_sensibles: int, rng) -> pd.DataFrame:
    dele = pd.DataFrame(DELEGATIONS, columns=["delegation", "gouvernorat", "lat", "lon", "population"])
    dele["d_centre"] = haversine_km(dele.lat, dele.lon, *CENTRE_TUNIS)
    if n_zones <= len(dele):
        dele = dele.nsmallest(n_zones, "d_centre").reset_index(drop=True)
        dele["k"] = 1
    else:
        dele["k"] = 1
        for _ in range(n_zones - len(dele)):  # découper les plus peuplées
            i = (dele.population / dele.k).idxmax()
            dele.loc[i, "k"] += 1

    lignes = []
    for d in dele.itertuples():
        for _ in range(d.k):
            lat, lon = decaler(d.lat, d.lon, 0.3 if d.k == 1 else 1.5, rng)
            pop = d.population / d.k
            lignes.append(dict(delegation=d.delegation, lat=round(lat, 5), lon=round(lon, 5),
                               nb_users=int(round(pop * PART_ABONNES * rng.lognormal(0, 0.15))),
                               debit_mbps_user=round(rng.uniform(*DEBIT_USER), 3), sensible=0))
    zones = pd.DataFrame(lignes)
    zones.insert(0, "zone_id", [f"Z{i + 1:02d}" for i in range(len(zones))])

    # zones sensibles : la plus proche de chaque lieu sensible, sans doublon
    for _, plat, plon in POI_SENSIBLES:
        if zones.sensible.sum() >= n_sensibles:
            break
        j = haversine_km(zones.lat, zones.lon, plat, plon).idxmin()
        zones.loc[j, "sensible"] = 1
    return zones


# --- 2. Sites candidats -----------------------------------------------------
def generer_sites(zones: pd.DataFrame, n_sites: int, n_total: int, rng) -> pd.DataFrame:
    pts = zones[["lat", "lon"]].to_numpy()
    demande = (zones.nb_users * zones.debit_mbps_user).to_numpy()
    centres, lab = kmoyennes(pts, demande, n_sites, rng)

    sites = []
    for c in range(n_sites):
        lat, lon = decaler(*centres[c], 0.2, rng)
        membres = zones[lab == c]
        rmax = haversine_km(membres.lat, membres.lon, lat, lon).max() if len(membres) else 0
        sites.append(dict(lat=round(lat, 5), lon=round(lon, 5), rmax=rmax,
                          demande_groupe=demande[lab == c].sum()))
    sites = pd.DataFrame(sites)
    sites.insert(0, "site_id", [f"S{i + 1:02d}" for i in range(n_sites)])

    D = matrice_distances(sites.lat, sites.lon, sites.lat, sites.lon)
    np.fill_diagonal(D, np.inf)
    # Portée : couvre son groupe avec marge et chevauche le site voisin (choix pour M1)
    sites["portee_km"] = np.clip(np.maximum(FACTEUR_PORTEE * sites.rmax, 1.1 * D.min(axis=1)),
                                 *PORTEE_KM).round(2)

    # Capacité radio : n_max canaux, réduite selon le nombre de voisins à < d_h pour que
    # l'allocation de M2 (co-canal et canal adjacent interdits) reste réalisable :
    # deg voisins + le site -> (deg+1) blocs séparés par deg canaux de garde.
    deg = (D < D_H_KM).sum(axis=1)
    n_canaux = np.where(deg == 0, N_MAX_CANAUX,
                        np.clip((n_total - deg) // (deg + 1), 1, N_MAX_CANAUX))
    sites["capa_mbps"] = n_canaux * capa_canal()
    sites["capa_users"] = (sites.capa_mbps / np.mean(DEBIT_USER) * rng.uniform(0.9, 1.1, n_sites)).round().astype(int)

    # Double couverture des zones sensibles : étendre la portée du 2e site le plus proche
    Dz = matrice_distances(zones.lat, zones.lon, sites.lat, sites.lon)
    for j in np.flatnonzero(zones.sensible.to_numpy()):
        for i in np.argsort(Dz[j])[:2]:
            if Dz[j, i] > sites.loc[i, "portee_km"]:
                sites.loc[i, "portee_km"] = round(float(np.ceil(Dz[j, i] * 1.1 * 100) / 100), 2)

    # Sites existants : les groupes les plus chargés (zones denses déjà équipées)
    n_exist = max(1, round(PART_EXISTANTS * n_sites))
    existants = sites.demande_groupe.nlargest(n_exist).index
    sites["existant"] = 0
    sites.loc[existants, "existant"] = 1
    sites["cout_install"] = np.where(sites.existant == 1,
                                     rng.uniform(*COUT_EXISTANT, n_sites),
                                     rng.uniform(*COUT_NOUVEAU, n_sites)).round(-3)
    return sites[["site_id", "lat", "lon", "cout_install", "capa_users", "capa_mbps", "portee_km", "existant"]]


# --- 3. Backbone ------------------------------------------------------------
def generer_backbone(sites: pd.DataFrame, n_noeuds: int, demande_totale_mbps: float, rng):
    n_coeur = 1 if n_noeuds <= 4 else 2
    n_agr = n_noeuds - n_coeur
    noeuds = [dict(node_id=f"C{i + 1}", type="coeur", lat=lat, lon=lon)
              for i, (_, lat, lon) in enumerate(NOEUDS_COEUR[:n_coeur])]
    centres, _ = kmoyennes(sites[["lat", "lon"]].to_numpy(), np.ones(len(sites)), n_agr, rng)
    # ordre angulaire autour du centre -> anneau d'agrégation
    ang = np.arctan2(centres[:, 0] - CENTRE_TUNIS[0], centres[:, 1] - CENTRE_TUNIS[1])
    for k, c in enumerate(np.argsort(ang)):
        noeuds.append(dict(node_id=f"A{k + 1}", type="agregation",
                           lat=round(centres[c, 0], 5), lon=round(centres[c, 1], 5)))
    noeuds = pd.DataFrame(noeuds)
    capa_coeur = 10 * math.ceil(demande_totale_mbps / 1000 * CROISSANCE_T2 * 1.5 / n_coeur / 10)
    noeuds["capa_sortie_gbps"] = np.where(noeuds.type == "coeur", capa_coeur, np.nan)

    pos = {r.node_id: (r.lat, r.lon) for r in noeuds.itertuples()}
    pos |= {r.site_id: (r.lat, r.lon) for r in sites.itertuples()}
    agr = [n for n in noeuds.node_id if n.startswith("A")]
    coeurs = [n for n in noeuds.node_id if n.startswith("C")]
    paires = []
    if len(agr) >= 3:                                  # anneau d'agrégation
        paires += [(agr[k], agr[(k + 1) % len(agr)]) for k in range(len(agr))]
    for a in agr:                                      # chaque agrégation -> cœur le plus proche
        paires.append((a, min(coeurs, key=lambda c: haversine_km(*pos[a], *pos[c]))))
    if len(coeurs) == 2:
        paires.append(tuple(coeurs))
    backbone = set(paires)
    # accès : chaque site -> ses 2 nœuds de backbone les plus proches
    for s in sites.site_id:
        for n in sorted(noeuds.node_id, key=lambda n: haversine_km(*pos[s], *pos[n]))[:2]:
            paires.append((s, n))

    liens = []
    for k, (u, v) in enumerate(paires):
        km = haversine_km(*pos[u], *pos[v]) * 1.3   # tracé réel ~30 % plus long
        coeur_reseau = (u, v) in backbone
        liens.append(dict(link_id=f"L{k + 1:02d}", u=u, v=v, longueur_km=round(km, 2),
                          cout_fixe=round(COUT_FIBRE_FIXE + COUT_FIBRE_KM * km, -2),
                          cout_capa=COUT_CAPA_GBPS * (1 if coeur_reseau else 1.5),
                          capa_max_gbps=100 if coeur_reseau else 10,
                          latence_ms=round(0.1 + 0.005 * km, 3)))
    return noeuds, pd.DataFrame(liens)


# --- 4. Tables temporelles, trafic, énergie, maintenance, paramètres --------
def generer_creneaux() -> pd.DataFrame:
    return pd.DataFrame({
        "h": range(1, 7),
        "libelle": ["00h-04h", "04h-08h", "08h-12h", "12h-16h", "16h-20h", "20h-24h"],
        "duree_h": 4.0,
        "facteur_horaire": [0.25, 0.35, 0.75, 0.85, 0.95, 1.0],   # pointe le soir
    })


def generer_energie(sites: pd.DataFrame, rng) -> pd.DataFrame:
    n = len(sites)
    batt = rng.uniform(20, 40, n).round(1)   # kWh (Li-ion 48 V, 400 à 800 Ah)
    return pd.DataFrame({
        "site_id": sites.site_id,
        "p0_kw": rng.uniform(1.5, 3.0, n).round(2),       # baseband, climatisation
        "p_canal_kw": rng.uniform(0.4, 0.6, n).round(2),  # par canal radio actif
        "p_trafic_kw": 0.0006,                            # par Mbps écoulé
        "batt_max_kwh": batt,
        "reserve_kwh": (0.3 * batt).round(1),
        "batt_init_kwh": (0.6 * batt).round(1),
        "p_charge_kw": 5.0,
        "p_decharge_kw": 5.0,
    })


def generer_maintenance(sites: pd.DataFrame, rng) -> pd.DataFrame:
    n = len(sites)
    alarme = np.zeros(n, dtype=int)
    alarme[rng.choice(n, size=max(1, n // 12), replace=False)] = 1
    return pd.DataFrame({
        "site_id": sites.site_id,
        "duree_intervention_h": rng.choice([0.5, 1.0, 1.5, 2.0], n),
        "priorite_base": rng.integers(1, 6, n),
        "en_alarme": alarme,
    })


def budget_minimal_sensibles(zones: pd.DataFrame, sites: pd.DataFrame) -> float:
    """Coût (heuristique) pour couvrir deux fois chaque zone sensible : sites existants
    + les 2 sites les moins chers à portée de chaque zone sensible."""
    Dz = matrice_distances(zones.lat, zones.lon, sites.lat, sites.lon)
    choisis = set(sites.index[sites.existant == 1])
    for j in np.flatnonzero(zones.sensible.to_numpy()):
        a_portee = sites.index[Dz[j] <= sites.portee_km.to_numpy()]
        choisis |= set(sites.loc[a_portee, "cout_install"].nsmallest(2).index)
    return float(sites.loc[sorted(choisis), "cout_install"].sum())


def generer_parametres(sites: pd.DataFrame, zones: pd.DataFrame, dims: dict) -> pd.DataFrame:
    nouveaux = sites.loc[sites.existant == 0, "cout_install"].sum()
    existants = sites.loc[sites.existant == 1, "cout_install"].sum()
    # budget : existants + 55 % des sites neufs, et au moins la double couverture des zones sensibles
    budget = max(existants + 0.55 * nouveaux, 1.15 * budget_minimal_sensibles(zones, sites))
    P = [
        # (clé, valeur, module, description)
        ("budget_dt", round(budget, -4), "M1", "Budget d'installation (DT)"),
        ("nb_sites_max", len(sites) - max(1, len(sites) // 8), "M1", "Nombre maximal de sites ouverts"),
        ("taux_charge_max", RHO, "M1", "Taux de charge radio maximal ρ"),
        ("penalite_non_servi", 1000, "M1", "Pénalité par abonné non servi"),
        ("eps_distance", 1e-3, "M1", "Poids de la distance zone-site (par km x abonné)"),
        ("eps_cout", 1e-4, "M1", "Poids du coût d'installation"),
        ("largeur_canal_mhz", LARGEUR_CANAL_MHZ, "M2", "Largeur commune des canaux (MHz)"),
        ("efficacite_spectrale", EFFICACITE, "M2", "Efficacité spectrale par site (bit/s/Hz)"),
        ("n_max_canaux", N_MAX_CANAUX, "M2", "Canaux maximum par station"),
        ("d_h_km", D_H_KM, "M2", "Distance d'interférence forte (co-canal interdit)"),
        ("d_s_km", D_S_KM, "M2", "Distance d'interférence modérée (pénalisée)"),
        ("poids_interference", 20_000, "M2", "Poids g d'un conflit modéré à distance nulle (DT)"),
        ("marge_theta", 0.2, "M3", "Marge de sécurité sur la capacité des liens"),
        ("cout_exploitation_gbps", 100, "M3", "Coût d'exploitation par Gbps acheminé et par phase (DT)"),
        ("part_protegee_sensible", 1.0, "M4", "Part du trafic protégée pour un site servant une zone sensible"),
        ("part_protegee_defaut", 0.7, "M4", "Part du trafic protégée pour les autres sites"),
        ("penalite_non_protege", 100_000, "M4", "Pénalité par Gbps non protégé"),
        ("m4_nb_coupures", 10, "M4", "Coupures étudiées si le plan de réduction s'applique"),
        ("penalite_critique", 100, "M5", "Pénalité par Mbps critique écrêté (>= 100 x revenu critique)"),
        ("kappa_latence", 1e-4, "M5", "Poids de la latence totale"),
        ("gmax_kw", 10, "M6", "Puissance souscrite par site (kW)"),
        ("rendement_charge", 0.95, "M6", "Rendement de charge de la batterie"),
        ("rendement_decharge", 0.95, "M6", "Rendement de décharge de la batterie"),
        ("penalite_energie", 50, "M6", "Pénalité par kWh non fourni (DT)"),
        ("depot_lat", DEPOT[1], "M7", "Latitude du dépôt"),
        ("depot_lon", DEPOT[2], "M7", "Longitude du dépôt"),
        ("vitesse_kmh", 25, "M7", "Vitesse moyenne en ville (km/h)"),
        ("facteur_detour", 1.3, "M7", "Rapport distance routière / vol d'oiseau"),
        ("tmax_h", 8, "M7", "Durée de travail du technicien (h)"),
        ("nb_sites_tournee", dims["sites_tournee"], "M7", "Sites candidats à la tournée"),
        ("a1_abonnes", 1.0, "M7", "Poids des abonnés (par millier) dans la priorité"),
        ("a2_non_protegeable", 3.0, "M7", "Bonus de priorité d'un site non protégeable (M4)"),
        ("a3_energie", 2.0, "M7", "Poids du stress batterie (M6) dans la priorité"),
        ("lambda_trajet", 0.1, "M7", "Poids du temps de trajet (par heure)"),
    ]
    return pd.DataFrame(P, columns=["cle", "valeur", "module", "description"]).astype({"valeur": str})


# --- Assemblage -------------------------------------------------------------
def generer(taille: str, sortie: Path) -> dict:
    conf = settings()["generateur"]
    dims = conf["tailles"][taille]
    rng = np.random.default_rng(conf["graine"])
    sortie.mkdir(parents=True, exist_ok=True)

    n_sensibles = 3 if taille == "mini" else 6
    zones = generer_zones(dims["zones"], n_sensibles, rng)
    sites = generer_sites(zones, dims["sites"], dims["canaux"], rng)
    demande_totale = float((zones.nb_users * zones.debit_mbps_user).sum())
    noeuds, liens = generer_backbone(sites, dims["noeuds_backbone"], demande_totale, rng)

    canaux = [{"canal_id": c + 1, "cout_activation": float(round(rng.uniform(40_000, 80_000), -3))}
              for c in range(dims["canaux"])]
    classes = [
        {"classe": "crit", "part_trafic": 0.2, "revenu_mbps": 0.9, "latence_max_ms": 0.45},
        {"classe": "be", "part_trafic": 0.8, "revenu_mbps": 0.3, "latence_max_ms": None},
    ]
    periodes = pd.DataFrame({"t": [1, 2], "libelle": ["Déploiement initial", "Extension (an 3)"],
                             "croissance": [1.0, CROISSANCE_T2],
                             "actualisation": [1.0, round(1 / (1 + TAUX_ACTU) ** ANNEES_T2, 4)]})
    tarifs = pd.DataFrame({"h": range(1, 7), "prix_dt_kwh": [0.20, 0.20, 0.28, 0.28, 0.40, 0.40],
                           "dispo_reseau": 1})

    sites.to_csv(sortie / "sites_candidats.csv", index=False)
    zones.to_csv(sortie / "zones_demande.csv", index=False)
    (sortie / "canaux.json").write_text(json.dumps(canaux, indent=2), encoding="utf-8")
    noeuds.to_csv(sortie / "noeuds_backbone.csv", index=False)
    liens.to_csv(sortie / "liens_candidats.csv", index=False)
    periodes.to_csv(sortie / "periodes.csv", index=False)
    generer_creneaux().to_csv(sortie / "creneaux.csv", index=False)
    (sortie / "classes_trafic.json").write_text(json.dumps(classes, indent=2, ensure_ascii=False), encoding="utf-8")
    generer_energie(sites, rng).to_excel(sortie / "energie_sites.xlsx", index=False)
    tarifs.to_csv(sortie / "tarifs_energie.csv", index=False)
    generer_maintenance(sites, rng).to_csv(sortie / "maintenance_sites.csv", index=False)
    generer_parametres(sites, zones, dims).to_excel(sortie / "parametres.xlsx", index=False)

    return bilan(zones, sites, liens, demande_totale)


def bilan(zones, sites, liens, demande_totale) -> dict:
    """Contrôles de cohérence affichés après génération."""
    Dz = matrice_distances(zones.lat, zones.lon, sites.lat, sites.lon)
    a_portee = Dz <= sites.portee_km.to_numpy()[None, :]
    Ds = matrice_distances(sites.lat, sites.lon, sites.lat, sites.lon)
    paires_h = int(((Ds < D_H_KM).sum() - len(sites)) / 2)
    capa_util = RHO * sites.capa_mbps.sum()
    return {
        "zones": len(zones), "sites": len(sites), "liens": len(liens),
        "abonnes": int(zones.nb_users.sum()),
        "demande_totale_mbps": round(demande_totale),
        "capacite_radio_utile_mbps": round(capa_util),
        "zones_couvrables_pct": round(100 * a_portee.any(axis=1).mean(), 1),
        "zones_sensibles": int(zones.sensible.sum()),
        "sensibles_doublement_couvrables": int((a_portee[zones.sensible.to_numpy() == 1].sum(axis=1) >= 2).sum()),
        "paires_interference_forte": paires_h,
        "couples_zone_site_a_portee": int(a_portee.sum()),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Génère les 12 fichiers d'entrée de TunisNet-Opt.")
    p.add_argument("--taille", choices=["mini", "normale"], default=settings()["generateur"]["taille_defaut"])
    p.add_argument("--sortie", type=Path, default=None)
    a = p.parse_args()
    sortie = (RACINE / a.sortie) if a.sortie else chemin("data_raw")
    b = generer(a.taille, sortie)
    print(f"Jeu « {a.taille} » écrit dans {sortie}")
    for k, v in b.items():
        print(f"  {k:36s} {v}")


if __name__ == "__main__":
    main()
