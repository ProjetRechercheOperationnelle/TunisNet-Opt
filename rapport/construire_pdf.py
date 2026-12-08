"""Construit le compte rendu PDF remis (court) ou le rapport complet.

    python rapport/construire_pdf.py             ->  rapport/TunisNet-Opt_compte_rendu.pdf
    python rapport/construire_pdf.py --complet   ->  rapport/TunisNet-Opt_rapport_complet.pdf

Compte rendu : page de garde et membres (sections/01), puis rapport/compte_rendu/ (domaine et
architecture, application, scénarios, limites) ; le chapitre 3 (problème et modèle de chaque module)
est extrait automatiquement de sections/05_*.md, pour rester à jour avec le rapport complet.

Aucune installation de LaTeX : Pandoc convertit les chapitres en une page HTML (formules en MathML),
puis Microsoft Edge (ou Chrome) l'imprime en PDF. Pandoc est fourni avec Anaconda.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
SECTIONS = ICI / "sections"
BUILD = ICI / "build"          # les chapitres référencent ../figures/ : même profondeur que sections/
COMPTE_RENDU = ICI / "compte_rendu"  # chapitres condensés du compte rendu remis
PDF = ICI / "TunisNet-Opt_compte_rendu.pdf"
PDF_COMPLET = ICI / "TunisNet-Opt_rapport_complet.pdf"

NAVIGATEURS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 10.5pt; line-height: 1.45;
       color: #1F2933; max-width: none; margin: 0; }
h1 { color: #C8102E; font-size: 20pt; border-bottom: 2px solid #C8102E; padding-bottom: 4px;
     page-break-before: always; margin-top: 0; }
h2 { font-size: 14pt; margin-top: 1.2em; color: #1F2933; }
h3 { font-size: 12pt; }
h1, h2, h3 { page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 0.6em 0 1em 0; font-size: 9.5pt;
        page-break-inside: auto; }
tr { page-break-inside: avoid; }
th, td { border: 1px solid #D5DBE3; padding: 4px 6px; vertical-align: top; }
th { background: #F3F5F8; }
img { max-width: 100%; max-height: 118mm; width: auto; display: block; margin: 0.4em auto; page-break-inside: avoid; }
pre { background: #F6F8FA; border: 1px solid #E3E8EF; border-radius: 4px; padding: 8px; font-size: 8.5pt;
      white-space: pre-wrap; page-break-inside: avoid; }
code { font-family: Consolas, "Courier New", monospace; font-size: 0.92em; }
blockquote { border-left: 4px solid #C8102E; margin: 0.8em 0; padding: 0.2em 0.9em; background: #FCF3F4; }
p > em:only-child { display: block; color: #52606D; font-size: 9.5pt; text-align: center; }
math[display="block"] { margin: 0.6em 0; }
#TOC { page-break-before: always; page-break-after: always; }
#TOC > ul { list-style: none; padding-left: 0; }
#TOC ul ul { list-style: none; padding-left: 1.4em; }
#TOC a { color: #1F2933; text-decoration: none; }
.garde-bloc > div:first-of-type { text-align: center; padding-top: 45mm; }
.garde-bloc > div:first-of-type h1 { page-break-before: avoid; border: none; font-size: 32pt; }
.garde-bloc > div:first-of-type h2 { font-size: 15pt; color: #52606D; }
.garde-bloc td img { width: 28mm; height: 34mm; object-fit: cover; margin: 0; }
"""


def _cle(p: Path):  # 05_1 avant 05_2, et 10 après 09
    return [int(x) if x.isdigit() else x for x in p.stem.split("_")]


def chapitres() -> list[Path]:
    """Rapport complet : tous les chapitres de rapport/sections/."""
    return sorted(SECTIONS.glob("[0-9]*.md"), key=_cle)


# Dans le compte rendu, le modèle de chaque module s'arrête avant ces paragraphes (détails hors programme)
_FIN_MODELE = ("**Mode exploitation", "**Choix de modélisation", "**Infaisabilité")
_RENVOI = re.compile(r"\s*\((?:voir )?(?:le )?(?:chapitre|section)s? [0-9][^)]*\)")


def _modeles() -> Path:
    """Chapitre 3 du compte rendu, extrait des chapitres 5.k : problème et modèle mathématique complet
    (ensembles, paramètres, variables, objectif, contraintes, classe) de chaque module."""
    lignes = ["# 3. Les problèmes et leurs modèles mathématiques", ""]
    for f in sorted(SECTIONS.glob("05_*.md"), key=_cle):
        partie, garder = None, False
        for ligne in f.read_text(encoding="utf-8").splitlines():
            if ligne.startswith("# "):  # « # 5.3 M3 : ... » -> « ## 3.3 M3 : ... »
                lignes += ["## 3." + ligne[2:].split(".", 1)[1], ""]
                continue
            if ligne.startswith("## "):
                partie = ligne[3:].strip()
                garder = partie in ("Problème", "Modèle")
                if garder:
                    lignes.append("### " + partie)
                continue
            if partie == "Modèle" and ligne.startswith(_FIN_MODELE):
                garder = False
            if garder:
                lignes.append(_RENVOI.sub("", ligne))
        lignes.append("")
    sortie = BUILD / "03_modeles.md"
    sortie.write_text("\n".join(lignes), encoding="utf-8")
    return sortie


def construire(complet: bool = False) -> Path:
    pandoc = shutil.which("pandoc")
    if not pandoc:
        sys.exit("Pandoc introuvable (il est fourni avec Anaconda : conda install pandoc).")
    BUILD.mkdir(exist_ok=True)
    (BUILD / "rapport.css").write_text(CSS, encoding="utf-8")
    garde = SECTIONS / "01_garde_membres.md"  # hors table des matières : bloc HTML avant la TOC
    if complet:
        reste = chapitres()[1:]
    else:
        cr = sorted(COMPTE_RENDU.glob("[0-9]*.md"), key=_cle)
        reste = [cr[0], _modeles(), *cr[1:]]
    html = BUILD / ("rapport.html" if complet else "compte_rendu.html")
    subprocess.run(
        [pandoc, *map(str, reste), "-f", "commonmark_x", "-t", "html5",
         "-s", "--mathml", "--toc", "--toc-depth=2", "-c", "rapport.css",
         "--metadata", "title=TunisNet-Opt", "--metadata", "lang=fr",
         "-B", str(_garde_html(pandoc, garde)), "-o", str(html)],
        check=True)
    # Pandoc place le titre en en-tête : on le masque (la page de garde le contient déjà)
    texte = html.read_text(encoding="utf-8").replace('<header id="title-block-header">',
                                                     '<header id="title-block-header" style="display:none">')
    html.write_text(texte, encoding="utf-8")
    return html


def _garde_html(pandoc: str, garde: Path) -> Path:
    """Page de garde et page des membres converties à part (insérées avant la table des matières)."""
    sortie = BUILD / "garde.html"
    corps = subprocess.run([pandoc, str(garde), "-f", "commonmark_x", "-t", "html5"],
                           check=True, capture_output=True).stdout.decode("utf-8")
    sortie.write_text(f'<div class="garde-bloc">{corps}</div>', encoding="utf-8")
    return sortie


def imprimer(html: Path, pdf: Path) -> Path:
    nav = next((n for n in NAVIGATEURS if Path(n).exists()), None)
    if not nav:
        sys.exit(f"Edge ou Chrome introuvable : ouvrir {html} dans un navigateur et l'imprimer en PDF.")
    subprocess.run([nav, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    "--print-to-pdf-no-header", "--virtual-time-budget=20000",
                    f"--print-to-pdf={pdf}", html.as_uri()], check=True, capture_output=True)
    return pdf


if __name__ == "__main__":
    complet = "--complet" in sys.argv
    pdf = imprimer(construire(complet), PDF_COMPLET if complet else PDF)
    print(f"{pdf} ({pdf.stat().st_size / 1e6:.1f} Mo)")
