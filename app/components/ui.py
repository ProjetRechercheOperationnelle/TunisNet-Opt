"""Briques d'interface communes à toutes les pages (Membre 7).

- configurer_page() : configuration de la page + feuille de style commune (à appeler en premier) ;
- entete() : bandeau de titre ;
- badge() / statut_module() : pastilles de statut des runs ;
- MODULES : fiche de chaque module (nom, classe, rôle, entrées, sorties) pour l'accueil et la page Modules.
"""
from __future__ import annotations

import html
from pathlib import Path

import pandas as pd
import streamlit as st

ROUGE, BLEU, VERT, ORANGE, GRIS, VIOLET = "#C8102E", "#1565C0", "#2E7D32", "#EF6C00", "#9AA5B1", "#6A1B9A"

MODULES = {
    "M1": {"nom": "Antennes", "classe": "PLNE", "icone": ":material/cell_tower:", "principal": True,
           "role": "Choisit les sites d'antennes à ouvrir et rattache chaque zone d'abonnés à un site.",
           "entrees": "sites candidats, zones de demande, budget", "sorties": "sites ouverts, demande par site"},
    "M2": {"nom": "Fréquences", "classe": "PLM", "icone": ":material/settings_input_antenna:", "principal": True,
           "role": "Attribue les canaux radio aux sites en limitant les interférences et le coût des licences.",
           "entrees": "sites de M1, canaux", "sorties": "canaux par site, capacité radio"},
    "M3": {"nom": "Backbone", "classe": "PLM", "icone": ":material/hub:", "principal": True,
           "role": "Construit le réseau de fibre sur deux phases, au moindre coût actualisé.",
           "entrees": "demande de M1, liens candidats", "sorties": "liens actifs, capacités"},
    "M4": {"nom": "Sécurisation", "classe": "PLM", "icone": ":material/shield:", "principal": False,
           "role": "Ajoute des liens de secours pour survivre à la coupure d'une fibre.",
           "entrees": "réseau de M3", "sorties": "secours, trafic non protégé"},
    "M5": {"nom": "Routage", "classe": "PL", "icone": ":material/route:", "principal": True,
           "role": "Achemine le trafic de chaque station avec garantie de latence, et calcule les duales.",
           "entrees": "M1, M2, M3, M4", "sorties": "flux, écrêtement, duales π ν μ"},
    "M6": {"nom": "Énergie", "classe": "PL", "icone": ":material/battery_charging_full:", "principal": False,
           "role": "Planifie achats d'électricité et batteries sur une journée, coupures comprises.",
           "entrees": "sites de M1, canaux de M2, tarifs", "sorties": "achats, stocks, duales λ"},
    "M7": {"nom": "Maintenance", "classe": "PLNE", "icone": ":material/engineering:", "principal": False,
           "role": "Organise la tournée d'un technicien vers les sites les plus prioritaires.",
           "entrees": "M1, M4, M6", "sorties": "ordre de visite, horaires"},
}

TYPES_SCENARIO = {"reference": "Référence", "planification": "Planification", "panne": "Panne"}

STATUTS = {
    "optimal": ("Optimal", VERT, "#E8F5E9"),
    "limite_temps_solution": ("Limite de temps", ORANGE, "#FFF3E0"),
    "limite_temps_sans_solution": ("Sans solution", ROUGE, "#FDECEA"),
    "infaisable": ("Infaisable", ROUGE, "#FDECEA"),
    "erreur": ("Erreur", ROUGE, "#FDECEA"),
    None: ("Non lancé", GRIS, "#F0F2F5"),
}

_CSS = """
<style>
/* ---- mise en page ---- */
.block-container {padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1400px;}
h1, h2, h3 {letter-spacing: -0.01em;}
h2 {font-size: 1.35rem !important; margin-top: 0.6rem;}
h3 {font-size: 1.1rem !important;}

/* ---- cartes KPI (st.metric partout, y compris dans les onglets) ---- */
div[data-testid="stMetric"] {
    background: #FFFFFF; border: 1px solid #E3E8EF; border-radius: 0.75rem;
    padding: 0.85rem 1rem 0.75rem 1rem; box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
    height: 100%;
}
div[data-testid="stMetric"]:hover {border-color: #C9D2DD;}
div[data-testid="stMetricLabel"] p {font-size: 0.8rem; color: #52606D; font-weight: 500;}
div[data-testid="stMetricValue"] {font-size: 1.45rem; font-weight: 650; color: #1F2933;}

/* ---- onglets ---- */
div[data-baseweb="tab-list"] {gap: 0.25rem;}
button[data-baseweb="tab"] {padding: 0.4rem 0.9rem; border-radius: 0.5rem 0.5rem 0 0;}

/* ---- expanders et tableaux ---- */
details[data-testid="stExpander"] {background: #FFFFFF; border-radius: 0.75rem;}
div[data-testid="stDataFrame"] {border-radius: 0.6rem; overflow: hidden;}

/* ---- barre latérale ---- */
section[data-testid="stSidebar"] {background: #FFFFFF;}

/* ---- bandeau de titre ---- */
.tn-entete {background: linear-gradient(120deg, #FFFFFF 0%, #FFFFFF 55%, #FCEBEE 100%);
            border: 1px solid #E3E8EF; border-radius: 1rem; padding: 1.2rem 1.5rem; margin-bottom: 1.2rem;}
.tn-entete .tn-surtitre {font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.08em;
                         color: #C8102E; font-weight: 700;}
.tn-entete h1 {font-size: 1.85rem; margin: 0.1rem 0 0.2rem 0; padding: 0; color: #1F2933;}
.tn-entete p {margin: 0; color: #52606D; font-size: 0.95rem;}

/* ---- pastilles et cartes ---- */
.tn-badge {display: inline-flex; align-items: center; gap: 0.35rem; padding: 0.12rem 0.55rem;
           border-radius: 999px; font-size: 0.75rem; font-weight: 600; white-space: nowrap;}
.tn-badge i {width: 0.5rem; height: 0.5rem; border-radius: 50%; display: inline-block;}
.tn-carte {background: #FFFFFF; border: 1px solid #E3E8EF; border-radius: 0.8rem; padding: 0.8rem 0.9rem;
           height: 100%; box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);}
.tn-carte .tn-code {font-size: 0.75rem; font-weight: 700; color: #C8102E;}
.tn-carte .tn-nom {font-size: 1rem; font-weight: 650; color: #1F2933; margin: 0.05rem 0 0.35rem 0;}
.tn-carte .tn-meta {font-size: 0.72rem; color: #7B8794; margin-top: 0.45rem; display: flex;
                    justify-content: space-between; gap: 0.3rem; white-space: nowrap;}
.tn-module {background: #FFFFFF; border: 1px solid #E3E8EF; border-left: 4px solid #C8102E;
            border-radius: 0.8rem; padding: 0.9rem 1.1rem; margin: 0.4rem 0 1rem 0;}
.tn-module .tn-ligne {display: flex; flex-wrap: wrap; gap: 1.4rem; margin-top: 0.5rem; font-size: 0.82rem;
                      color: #52606D;}
.tn-module .tn-ligne b {color: #1F2933;}
.tn-vide {text-align: center; padding: 2.2rem 1rem; border: 1px dashed #C9D2DD; border-radius: 1rem;
          color: #52606D; background: #FFFFFF;}
</style>
"""


def configurer_page(titre: str, icone: str = ":material/cell_tower:", large: bool = True) -> None:
    """Configuration de la page (titre de l'onglet du navigateur) et feuille de style commune."""
    try:
        st.set_page_config(page_title=f"{titre} · TunisNet-Opt", page_icon=icone,
                           layout="wide" if large else "centered")
    except st.errors.StreamlitAPIException:
        pass  # déjà configurée par la navigation
    st.markdown(_CSS, unsafe_allow_html=True)


ASSETS = Path(__file__).resolve().parents[1] / "assets"


def marque_sidebar() -> None:
    """Logo en haut de la barre latérale (icône seule quand elle est repliée) et pied de page."""
    st.logo(str(ASSETS / "logo.svg"), size="large", icon_image=str(ASSETS / "logo_icone.svg"))
    st.sidebar.caption("Réseau 4G/5G du Grand Tunis · 7 modèles Gurobi · projet de recherche opérationnelle")


def entete(titre: str, sous_titre: str = "", surtitre: str = "") -> None:
    sur = f'<div class="tn-surtitre">{html.escape(surtitre)}</div>' if surtitre else ""
    st.markdown(f'<div class="tn-entete">{sur}<h1>{html.escape(titre)}</h1>'
                f'<p>{html.escape(sous_titre)}</p></div>', unsafe_allow_html=True)


def badge(statut: str | None) -> str:
    libelle, couleur, fond = STATUTS.get(statut, STATUTS["erreur"] if statut else STATUTS[None])
    return (f'<span class="tn-badge" style="color:{couleur};background:{fond}">'
            f'<i style="background:{couleur}"></i>{libelle}</span>')


def vide(message: str) -> None:
    st.markdown(f'<div class="tn-vide">{message}</div>', unsafe_allow_html=True)


def derniers_runs(db, scenario: str) -> pd.DataFrame:
    """Dernier run de chaque module pour un scénario (index : module)."""
    runs = db.lire("runs", scenario)
    if runs.empty:
        return runs
    return runs.sort_values("run_id").groupby("module").tail(1).set_index("module")


def carte_module(code: str, run: pd.Series | None) -> str:
    m = MODULES[code]
    statut = None if run is None else run.statut
    temps = "—" if run is None or pd.isna(run.temps_s) else f"{run.temps_s:.2f} s"
    role = "Principal" if m["principal"] else "Complémentaire"
    return (f'<div class="tn-carte"><div class="tn-code">{code} · {m["classe"]}</div>'
            f'<div class="tn-nom">{m["nom"]}</div>{badge(statut)}'
            f'<div class="tn-meta"><span>{role}</span><span>{temps}</span></div></div>')


def fiche_module(code: str, run: pd.Series | None) -> None:
    m = MODULES[code]
    statut = None if run is None else run.statut
    quand = "" if run is None else f" · dernier run : {str(run.horodatage)[:16].replace('T', ' ')}"
    st.markdown(
        f'<div class="tn-module"><div style="display:flex;justify-content:space-between;align-items:center;'
        f'gap:1rem;flex-wrap:wrap"><div><span class="tn-code" style="color:#C8102E;font-weight:700">'
        f'{code} · {m["classe"]} · {"module principal" if m["principal"] else "module complémentaire"}</span>'
        f'<div style="font-size:1.25rem;font-weight:650;color:#1F2933">{m["nom"]}</div></div>'
        f'<div>{badge(statut)}<span style="font-size:0.75rem;color:#7B8794">{quand}</span></div></div>'
        f'<div style="color:#52606D;margin-top:0.3rem">{m["role"]}</div>'
        f'<div class="tn-ligne"><span><b>Entrées</b> · {m["entrees"]}</span>'
        f'<span><b>Sorties</b> · {m["sorties"]}</span></div></div>', unsafe_allow_html=True)
