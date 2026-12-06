"""Graphiques Plotly communs (Membre 7). Palette et mise en forme partagées par les 7 onglets."""
import plotly.graph_objects as go

COULEURS_STATUT = {"optimal": "#2E7D32", "limite_temps_solution": "#F9A825",
                   "limite_temps_sans_solution": "#C62828", "infaisable": "#C62828", "erreur": "#C62828"}


def mise_en_forme(fig: go.Figure, titre: str = "") -> go.Figure:
    fig.update_layout(title=titre, template="plotly_white", margin=dict(l=20, r=20, t=50, b=20))
    return fig
