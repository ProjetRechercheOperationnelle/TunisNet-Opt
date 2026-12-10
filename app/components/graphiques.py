"""Graphiques Plotly communs (Membre 7). Palette et mise en forme partagées par les 7 onglets.

Le thème « tunisnet » est enregistré à l'import et devient le thème par défaut : police, grille
discrète, palette de la marque, légende horizontale. mise_en_forme() garde la même signature.
"""
import plotly.graph_objects as go
import plotly.io as pio

COULEURS_STATUT = {"optimal": "#2E7D32", "limite_temps_solution": "#F9A825",
                   "limite_temps_sans_solution": "#C62828", "infaisable": "#C62828", "erreur": "#C62828"}

PALETTE = ["#C8102E", "#1565C0", "#2E7D32", "#EF6C00", "#6A1B9A", "#00838F", "#9E9D24", "#5D4037"]

_theme = go.layout.Template(pio.templates["plotly_white"])
_theme.layout.update(
    font=dict(family="Source Sans Pro, Segoe UI, sans-serif", size=13, color="#1F2933"),
    colorway=PALETTE,
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    title=dict(font=dict(size=15, color="#1F2933"), x=0, xanchor="left", y=0.97),
    xaxis=dict(gridcolor="#EEF1F5", linecolor="#D5DCE4", zerolinecolor="#D5DCE4", ticks=""),
    yaxis=dict(gridcolor="#EEF1F5", linecolor="#D5DCE4", zerolinecolor="#D5DCE4", ticks=""),
    legend=dict(orientation="h", yanchor="top", y=-0.18, x=0, bgcolor="rgba(0,0,0,0)"),
    hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#D5DCE4", font=dict(color="#1F2933")),
    bargap=0.25,
)
pio.templates["tunisnet"] = _theme
pio.templates.default = "tunisnet"


def mise_en_forme(fig: go.Figure, titre: str = "") -> go.Figure:
    fig.update_layout(title=titre, template="tunisnet", margin=dict(l=10, r=10, t=50, b=10))
    return fig
