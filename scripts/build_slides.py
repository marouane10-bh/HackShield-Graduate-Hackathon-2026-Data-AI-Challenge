"""Build docs/presentation_predestinato.pdf (Beamer) from results/.

Every number comes from results/metrics.json or from the per-claim outputs.
Usage: python scripts/build_slides.py   (after `python -m vericlaim evaluate`)
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_report import esc, frac  # noqa: E402

OUT_DIR = ROOT / "docs" / "slides"
PDF = ROOT / "docs" / "presentation_predestinato.pdf"


def case(cid: str) -> dict:
    return json.loads((ROOT / "results" / "cases" / cid / "decision.json").read_text())


def build() -> str:
    m = json.loads((ROOT / "results" / "metrics.json").read_text())
    o, sp, lat = m["overall"]["metrics"], m["splits"], m["latency"]
    c1, c3, c4 = case("CLM-SYN-001"), case("CLM-SYN-003"), case("CLM-SYN-004")
    pert = {r["perturbation"]: r for r in sp["perturbations"]["rows"]}
    first = m.get("extraction_variants_first_run", {"fields": {}})
    exv = m["extraction_variants"]

    def sig(signals: list[str]) -> str:
        return "\n".join(r"\item \texttt{" + esc(s.split(" [")[0]) + "}" for s in signals)

    split_rows = "\n".join(
        f"{esc(n)} & {s['metrics']['n_cases']} & {frac(s['metrics']['decision_accuracy'])} & "
        f"{frac(s['metrics']['route_accuracy'])} & {frac(s['metrics']['required_citation_recall'])} \\\\"
        for n, s in list(sp.items()) + [("total", m["overall"])])
    pert_rows = "\n".join(
        f"{esc(pert[k]['description'])} & {esc(pert[k]['route'])} & {esc(pert[k]['state'])} \\\\"
        for k in ("drop_estimate", "corrupt_image", "unreadable_estimate", "date_out_of_period",
                  "inflated_amount", "missing_field", "invented_citation", "peeking_arbiter", "flaky_arbiter"))
    amt_first = first["fields"].get("estimate_amount_eur", {})
    zone_first = first["fields"].get("estimate_zone", {})

    return rf"""\documentclass[10pt,aspectratio=169]{{beamer}}
\usetheme{{metropolis}}
\usepackage[T1]{{fontenc}}\usepackage[utf8]{{inputenc}}\usepackage[french]{{babel}}
\usepackage{{booktabs,tikz}}\usetikzlibrary{{positioning,arrows.meta}}
\setbeamertemplate{{frame footer}}{{VeriClaim -- équipe predestinato -- données 100\,\% synthétiques}}
\title{{VeriClaim}}
\subtitle{{Du dossier de sinistre à une décision vérifiable}}
\author{{Équipe predestinato}}
\institute{{HackShield Graduate Hackathon 2026 -- Data \& AI Challenge}}
\date{{}}
\begin{{document}}
\maketitle

\begin{{frame}}{{Le problème, notre réponse}}
\begin{{columns}}[T]
\column{{0.48\textwidth}}
\textbf{{Problème}}
\begin{{itemize}}
\item Photos, formulaires, devis : à croiser à la main
\item Une décision d'assurance doit être \alert{{justifiable}}
\item Un LLM qui « regarde tout » hallucine sans trace
\end{{itemize}}
\column{{0.48\textwidth}}
\textbf{{VeriClaim (niveau intermédiaire +)}}
\begin{{itemize}}
\item 3 modalités $\to$ un EvidenceStore typé
\item Arbitre \alert{{aveugle}} aux pièces brutes
\item Chaque affirmation cite une preuve qui existe
\item Doute $\Rightarrow$ humain ; 100\,\% local, 0\,EUR
\end{{itemize}}
\end{{columns}}
\end{{frame}}

\begin{{frame}}{{Architecture : le coordinateur est du code}}
\centering\footnotesize
\begin{{tikzpicture}}[node distance=4mm and 5mm, every node/.style={{draw,rounded corners,align=center,fill=white}}, >={{Stealth}}]
\node (val) {{Validation\\Pydantic}};
\node[right=of val, fill=orange!15] (orc) {{Orchestrateur\\déterministe}};
\node[above right=2mm and 6mm of orc] (img) {{Image\\(pixels)}};
\node[right=6mm of orc] (doc) {{Devis\\.txt/.pdf}};
\node[below right=2mm and 6mm of orc] (frm) {{Formulaire\\+ police}};
\node[right=of doc, fill=orange!25] (es) {{Evidence-\\Store}};
\node[right=of es] (an) {{Contrat BM25\\Cohérence\\Fraude}};
\node[right=of an, fill=orange!15] (arb) {{Arbitre\\aveugle}};
\node[below=6mm of arb] (cit) {{Validateur\\citations}};
\node[left=of cit] (out) {{Décision\\+ lettre}};
\draw[->] (val)--(orc); \draw[->] (orc)--(img); \draw[->] (orc)--(doc); \draw[->] (orc)--(frm);
\draw[->] (img)-|(es); \draw[->] (doc)--(es); \draw[->] (frm)-|(es); \draw[->] (es)--(an); \draw[->] (an)--(arb);
\draw[->] (arb)--(cit); \draw[->] (cit)--(out);
\end{{tikzpicture}}
\vspace{{3mm}}
\begin{{itemize}}\small
\item Image et devis en parallèle ; chaque panne devient un \alert{{état}} : \texttt{{invalid\_input}}, \texttt{{low\_quality}},
\texttt{{extraction\_failed}}, \texttt{{citation\_invalid}}, \texttt{{needs\_human\_review}}
\item Une pièce inutilisable est écrite dans l'EvidenceStore : l'arbitre sait qu'elle manque
\end{{itemize}}
\end{{frame}}

\begin{{frame}}[fragile]{{Démo 1 -- dossier normal \texttt{{CLM-SYN-001}}}}
\small
\begin{{itemize}}
\item Décision : \textbf{{{esc(c1['decision'])}}}, route \textbf{{{esc(c1['route'])}}}, score de fraude {c1['fraud_score']:.2f}, confiance {c1['confidence']}
\item Montant éligible : \textbf{{{c1['eligible_amount_eur']:g}\,EUR}}
\item {esc(c1['explanation'])}
\item Citations : \texttt{{\footnotesize {esc(', '.join(c1['citations']))}}}
\end{{itemize}}
\vfill\footnotesize Commande : \texttt{{bash scripts/demo.sh}} -- sorties dans \texttt{{results/cases/CLM-SYN-001/}}
\end{{frame}}

\begin{{frame}}{{Démo 2 -- dossier suspect \texttt{{CLM-SYN-003}}}}
\small
Décision \textbf{{{esc(c3['decision'])}}} -- route \textbf{{{esc(c3['route'])}}} -- score {c3['fraud_score']:.2f} ({esc(c3['fraud_risk'])})
\begin{{itemize}}\footnotesize
{sig(c3['fraud_signals'])}
\end{{itemize}}
\begin{{alertblock}}{{Pas d'accusation automatique}}
{esc(c3['explanation'])}
\end{{alertblock}}
\end{{frame}}

\begin{{frame}}{{Cas dégradés : le graphe va toujours jusqu'au bout}}
\centering\footnotesize
\begin{{tabular}}{{@{{}}lll@{{}}}}
\toprule Perturbation & Route & État \\ \midrule
{pert_rows}
\bottomrule
\end{{tabular}}
\end{{frame}}

\begin{{frame}}{{Traçabilité vérifiée par le code}}
\begin{{columns}}[T]
\column{{0.48\textwidth}}
\textbf{{Arbitre aveugle}}
\begin{{itemize}}\small
\item reçoit une copie détachée de l'EvidenceStore
\item hook \texttt{{sys.addaudithook}} : toute ouverture de fichier $\to$ rejet
\item test : pièces supprimées après extraction $\Rightarrow$ même décision
\end{{itemize}}
\column{{0.48\textwidth}}
\textbf{{Validateur, 3 niveaux}}
\begin{{itemize}}\small
\item existence : \texttt{{ev-*}} dans le store, \texttt{{C-xx}} dans le contrat \emph{{et}} récupéré
\item identifiants inventés dans le texte libre
\item cohérence : \texttt{{covered}} $\Rightarrow$ date, montant, période, franchise, C-01, C-05
\end{{itemize}}
\end{{columns}}
\vspace{{3mm}}
\small {o['citations_total']} citations, \alert{{{o['citations_existing_rate'] * 100:.0f}\,\% existantes}} ;
{o['schema_errors']} erreur de schéma ; {o['arbiter_regenerations']} régénérations ; {o['final_decisions_failing_validator']} décision finale invalide
\end{{frame}}

\begin{{frame}}{{Résultats mesurés}}
\centering\footnotesize
\begin{{tabular}}{{@{{}}lrlll@{{}}}}
\toprule Jeu & Cas & Décision & Routage & Citations requises \\ \midrule
{split_rows}
\bottomrule
\end{{tabular}}
\vspace{{2mm}}
\begin{{itemize}}\footnotesize
\item Extraction sur 8 devis aux formats variés : montant \alert{{{amt_first.get('ok', '-')}/{amt_first.get('n', '-')}}},
zone {zone_first.get('ok', '-')}/{zone_first.get('n', '-')} à la 1\textsuperscript{{re}} exécution
(dont 2 erreurs silencieuses) $\to$ {exv['fields']['estimate_amount_eur']['ok']}/{exv['fields']['estimate_amount_eur']['n']} après correction (plus indépendant)
\item Latence : moyenne {lat['mean_ms']:.0f}\,ms, p95 {lat['p95_ms']:.0f}\,ms par dossier ; coût 0\,EUR
\item Held-out écrit par nous, étiquettes committées avant exécution : robustesse, pas vérité de terrain
\end{{itemize}}
\end{{frame}}

\begin{{frame}}{{Ce que nous assumons}}
\small
\textbf{{\texttt{{CLM-SYN-004}} : risque {esc(c4['fraud_risk'])} ({c4['fraud_score']:.2f}) au lieu de « faible »}}
\begin{{itemize}}\footnotesize
\item devis daté avant la panne, sur la carrosserie (pas le moteur), 1850 vs 3100\,EUR : contradictions au sens de C-04
\item refus correct (C-02) ; nous n'avons pas ajusté le système à l'étiquette
\end{{itemize}}
\textbf{{Limites}}
\begin{{itemize}}\footnotesize
\item vision = marquages rouges du kit, \alert{{pas de vraies photos}} ; vue tirée du nom de fichier
\item pas d'OCR, contrat de 5 clauses, poids de fraude fixés à la main, pas d'audio
\item suite : détecteur entraîné sur VehiDE via l'interface \texttt{{DamageDetector}}
\end{{itemize}}
\end{{frame}}

\begin{{frame}}[standout]
Questions ?\\[4mm]
\normalsize \texttt{{python -m vericlaim evaluate}} -- tout chiffre de cette présentation en sort
\end{{frame}}
\end{{document}}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tex = OUT_DIR / "presentation.tex"
    tex.write_text(build(), encoding="utf-8")
    for _ in range(2):
        proc = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", tex.name],
                              cwd=OUT_DIR, capture_output=True, text=True, errors="replace")
        if proc.returncode != 0:
            print(proc.stdout[-3000:])
            raise SystemExit("pdflatex failed")
    shutil.copy(OUT_DIR / "presentation.pdf", PDF)
    for ext in ("aux", "log", "out", "pdf", "nav", "snm", "toc", "vrb"):
        (OUT_DIR / f"presentation.{ext}").unlink(missing_ok=True)
    print(f"wrote {PDF.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
