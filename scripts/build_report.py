"""Build docs/rapport_final_predestinato.pdf from results/metrics.json.

Every number in the report is read from metrics.json, from the code (fraud
weights, thresholds, perturbation list) or from git (held-out label commit).
Usage: python scripts/build_report.py   (after `python -m vericlaim evaluate`)
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from vericlaim import consistency, fraud, perturb  # noqa: E402
from vericlaim.arbiter import AUTO_MIN_CONFIDENCE  # noqa: E402

OUT_DIR = ROOT / "docs" / "rapport"
PDF = ROOT / "docs" / "rapport_final_predestinato.pdf"


def esc(s) -> str:
    s = str(s)
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"),
                 ("_", r"\_"), ("{", r"\{"), ("}", r"\}"), ("~", r"\textasciitilde{}"), ("^", r"\^{}"),
                 ("<", r"\textless{}"), (">", r"\textgreater{}")):
        s = s.replace(a, b)
    return s


def tt(s) -> str:
    return r"\texttt{" + esc(s) + "}"


def frac(m: dict) -> str:
    return "--" if m.get("rate") is None else f"{m['ok']}/{m['n']} ({m['rate'] * 100:.0f}\\,\\%)"


def mark(v) -> str:
    return "--" if v is None else (r"\textcolor{ok}{oui}" if v else r"\textcolor{ko}{\textbf{non}}")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def build() -> str:
    m = json.loads((ROOT / "results" / "metrics.json").read_text())
    o, conf, lat = m["overall"]["metrics"], m["overall"]["fraud_review_confusion"], m["latency"]
    sp = m["splits"]
    label_commit = git("log", "--diff-filter=A", "--format=%h (%ad)", "--date=short", "--",
                       "data/heldout/expected-results.json").splitlines()[-1]
    first_code_commit = git("log", "--diff-filter=A", "--format=%h", "--", "vericlaim/evaluate.py")
    syn004 = next(r for r in sp["dev"]["rows"] if r["claim_id"] == "CLM-SYN-004")

    split_rows = "\n".join(
        f"{esc(name)} & {s['metrics']['n_cases']} & {frac(s['metrics']['decision_accuracy'])} & "
        f"{frac(s['metrics']['route_accuracy'])} & {frac(s['metrics']['required_citation_recall'])} & "
        f"{frac(s['metrics']['fraud_risk_accuracy'])} \\\\"
        for name, s in list(sp.items()) + [("total", m["overall"])])
    dev_rows = "\n".join(
        f"{tt(r['claim_id'])} & {esc(r['decision'])} ({esc(r['expected_decision'])}) & {esc(r['route'])} & "
        f"{esc(r['fraud_risk'])} ({esc(r['expected_risk'])}) & {r['fraud_score']:.2f} & "
        f"{esc(', '.join(c for c in r['citations'] if c.startswith('C-')))} & {mark(r['all_ok'] and r['risk_ok'] is not False)} \\\\"
        for r in sp["dev"]["rows"])
    ho_rows = "\n".join(
        f"{tt(r['claim_id'])} & {esc(r['decision'])} & {esc(r['route'])} & {esc(r['fraud_risk'])} & "
        f"{esc(r['state'])} & {mark(r['all_ok'])} \\\\" for r in sp["heldout"]["rows"])
    pert_rows = "\n".join(
        f"{tt(r['perturbation'])} & {esc(r['description'])} & {esc(r['decision'])} / {esc(r['route'])} & "
        f"{esc(r['state'])} & {mark(r['all_ok'])} \\\\" for r in sp["perturbations"]["rows"])
    weight_rows = "\n".join(f"{tt(k)} & {w:.2f} & {esc(label)} \\\\" for k, (w, label) in fraud.WEIGHTS.items())
    stage_rows = "\n".join(f"{tt(k)} & {v:.3f} \\\\" for k, v in lat["per_stage_mean_ms"].items())
    state_rows = "\n".join(f"{tt(a)} & {esc(', '.join(f'{k}: {v}' for k, v in sorted(s.items())))} \\\\"
                           for a, s in m["overall"]["agent_states"].items())
    demo = m["demo_sample_claim"]
    demo_rows = "\n".join(f"{tt(k)} & {esc(v['ours'])} & {esc(v['expected'])} & {mark(v['match'])} \\\\"
                          for k, v in demo["checks"].items())
    ex, exv, first = m["extraction"], m["extraction_variants"], m.get("extraction_variants_first_run")
    fields = list(exv["fields"])
    extr_rows = "\n".join(
        f"{tt(k)} & {ex['fields'][k]['ok']}/{ex['fields'][k]['n']} & "
        f"{(str(first['fields'][k]['ok']) + '/' + str(first['fields'][k]['n'])) if first else '--'} & "
        f"{exv['fields'][k]['ok']}/{exv['fields'][k]['n']} \\\\" for k in fields)
    extr_img = ", ".join(f"{esc(k.replace('_', ' '))} {v['ok']}/{v['n']}" for k, v in ex["fields"].items() if k not in fields)
    first_errs = "; ".join(f"{tt(e['piece'].rsplit('/', 1)[-1])} : {esc(e['field'])} attendu {esc(e['expected'])}, "
                           f"obtenu {esc(e['got'])}" for e in (first or {}).get("errors", []))
    scores = [e for e in m["fraud_score_distribution"] if e["score"] > 0]
    score_rows = "\n".join(f"{tt(e['claim_id'])} & {e['score']:.3f} & {esc(e['expected_route'])} \\\\" for e in scores)
    n_zero = len(m["fraud_score_distribution"]) - len(scores)

    return rf"""\documentclass[11pt,a4paper]{{article}}
\usepackage[T1]{{fontenc}}
\usepackage[utf8]{{inputenc}}
\usepackage{{lmodern}}
\usepackage[french]{{babel}}
\usepackage[margin=2.2cm]{{geometry}}
\usepackage{{booktabs,longtable,tabularx,enumitem,microtype,fancyhdr}}
\usepackage[table]{{xcolor}}
\usepackage{{tikz}}
\usetikzlibrary{{positioning,arrows.meta}}
\usepackage[hidelinks]{{hyperref}}
\definecolor{{ok}}{{HTML}}{{1B7F3B}}\definecolor{{ko}}{{HTML}}{{B3261E}}\definecolor{{accent}}{{HTML}}{{1F4E79}}
\pagestyle{{fancy}}\fancyhf{{}}\lhead{{VeriClaim -- équipe predestinato}}\rhead{{HackShield 2026}}\cfoot{{\thepage}}
\setlist{{nosep,leftmargin=1.4em}}
\title{{\color{{accent}}\textbf{{VeriClaim}}\\[2pt]\large Rapport final -- HackShield Graduate Hackathon 2026, Data \& AI Challenge}}
\author{{Équipe \texttt{{predestinato}}}}
\date{{Chiffres générés le {esc(m['generated_at'])}}}
\begin{{document}}
\maketitle
\thispagestyle{{fancy}}

\begin{{abstract}}
Prototype local (CPU, sans clé API) qui transforme un dossier de sinistre automobile synthétique en
décision de couverture, routage, score de fraude explicable, citations vérifiées et projet de lettre.
Trois modalités (formulaire, image rastérisée, devis texte/PDF) alimentent un EvidenceStore conforme
au schéma officiel ; un arbitre aveugle aux pièces brutes décide à partir de cet espace seulement.
Sur {o['n_cases']} cas (4 officiels, {sp['heldout']['metrics']['n_cases']} held-out écrits par l'équipe,
{sp['perturbations']['metrics']['n_cases']} perturbations), la décision est correcte dans
{frac(o['decision_accuracy'])} des cas et le routage dans {frac(o['route_accuracy'])} ;
{o['citations_existing_rate'] * 100:.0f}\,\% des {o['citations_total']} citations existent.
Le risque de fraude diverge de l'étiquette officielle sur \texttt{{CLM-SYN-004}} : nous expliquons pourquoi
nous ne l'avons pas corrigé. Ces chiffres décrivent des données synthétiques et ne prédisent rien sur des dossiers réels.
\end{{abstract}}

\section{{Périmètre}}
Niveau visé : \textbf{{intermédiaire}} (deux modalités ou plus, EvidenceStore, RAG contractuel cité, score de
fraude élémentaire, revue humaine), avec des éléments du niveau avancé : arbitre aveugle garanti à
l'exécution, agents image et document en parallèle, banc de perturbations. Hors périmètre : audio,
portail de revue, persistance (Supabase), observabilité (Langfuse), modèle de vision entraîné.

\section{{Architecture}}
\begin{{center}}
\begin{{tikzpicture}}[node distance=5mm and 6mm, every node/.style={{draw,rounded corners,align=center,font=\footnotesize,fill=white}}, >={{Stealth}}]
\node (in) {{Dossier\\ \texttt{{claim.json}}}};
\node[right=of in] (val) {{Validation\\Pydantic}};
\node[right=of val, fill=accent!10] (orc) {{Orchestrateur\\déterministe}};
\node[above right=4mm and 8mm of orc] (img) {{Agent image\\(pixels)}};
\node[right=8mm of orc] (doc) {{Agent document\\(.txt/.pdf)}};
\node[below right=4mm and 8mm of orc] (frm) {{Agent formulaire\\+ police}};
\node[right=of doc, fill=accent!15] (es) {{EvidenceStore\\(schéma officiel)}};
\node[below=17mm of es] (ctr) {{Contrat BM25 · Cohérence · Fraude}};
\node[left=of ctr, fill=accent!10] (arb) {{Arbitre aveugle}};
\node[left=of arb] (cit) {{Validateur de\\citations (+1 essai)}};
\node[left=of cit] (out) {{Décision\\+ lettre}};
\draw[->] (in)--(val); \draw[->] (val)--(orc); \draw[->] (orc)--(img); \draw[->] (orc)--(doc); \draw[->] (orc)--(frm);
\draw[->] (img)-|(es); \draw[->] (doc)--(es); \draw[->] (frm)-|(es); \draw[<->] (es)--(ctr); \draw[->] (ctr)--(arb);
\draw[->] (arb)--(cit); \draw[->] (cit)--(out);
\end{{tikzpicture}}
\end{{center}}

Le coordinateur est du code : il fixe les étapes, les nouvelles tentatives et les états d'erreur
(\texttt{{invalid\_input}}, \texttt{{low\_quality}}, \texttt{{extraction\_failed}}, \texttt{{citation\_invalid}},
\texttt{{needs\_human\_review}}). Chaque pièce manquante ou inutilisable est écrite dans l'EvidenceStore
(\texttt{{ev-*-unusable}}), sans quoi l'arbitre ne pourrait pas distinguer \og pas de dommage\fg{{}} de \og pas de photo
exploitable\fg{{}}. Le graphe va toujours jusqu'au bout.

\begin{{tabularx}}{{\linewidth}}{{@{{}}lX@{{}}}}
\toprule
Composant & Méthode \\ \midrule
Agent image & rastérisation (CairoSVG/Pillow), contrôle qualité (décodage, taille, uniformité), segmentation \texttt{{red-marker-v1}}, surface $\to$ gravité \\
Agent document & extraction de texte (pypdf pour les PDF), expressions régulières : montant, date, zone, référence \\
Raisonneur contrat & découpage par clause, BM25 (titre pondéré $\times 2$), applicabilité décidée par le code \\
Auditeur de cohérence & date du devis vs sinistre, écart de montant (> {consistency.AMOUNT_MINOR_GAP * 100:.0f}\,\% ambigu, > {consistency.AMOUNT_MAJOR_GAP * 100:.0f}\,\% matériel), zones, gravité \\
Agrégateur de fraude & $s = 1-\prod_i (1-w_i)$ sur des signaux nommés ; faible < {fraud.LOW}, élevé $\geq$ {fraud.HIGH} \\
Arbitre & table de décision ordonnée ; automatique seulement si confiance $\geq$ {AUTO_MIN_CONFIDENCE} \\
\bottomrule
\end{{tabularx}}

\section{{Traçabilité}}
\begin{{itemize}}
\item \textbf{{Arbitre aveugle.}} Il reçoit une copie détachée de l'EvidenceStore ; pendant son appel, un hook
d'audit Python (\texttt{{sys.addaudithook}}) lève une erreur à toute ouverture de fichier. Un test supprime les
pièces après extraction et vérifie que la décision est identique.
\item \textbf{{Validateur de citations.}} (1) chaque \texttt{{ev-*}} existe dans l'EvidenceStore, chaque \texttt{{C-xx}}
existe dans le contrat \emph{{et}} a été récupéré ; (2) aucun identifiant inconnu dans l'explication ;
(3) cohérence avec la conclusion (un \texttt{{covered}} cite date, montant, période, franchise, C-01 et C-05 ;
une revue fraude cite C-04). Une sortie invalide est régénérée une fois, puis remplacée par une revue humaine.
\item \textbf{{Mesuré}} : {o['citations_total']} citations, {o['citations_existing_rate'] * 100:.0f}\,\% existantes ;
{o['final_decisions_failing_validator']} décision finale refusée par le validateur ({o['rejected_outputs']} sorties rejetées
explicitement et routées vers un humain) ; {o['arbiter_regenerations']} régénérations ; {o['schema_errors']} erreur de schéma.
\end{{itemize}}

\section{{Score de fraude}}
Poids fixés à la main (a priori documentés, pas un modèle appris : quatre cas étiquetés ne permettent pas d'apprendre
honnêtement). Un score élevé signifie \og à examiner par un humain\fg{{}}, jamais \og fraude\fg{{}} (clause C-04).

\begin{{center}}\small
\begin{{tabular}}{{@{{}}llp{{9cm}}@{{}}}}
\toprule Signal & Poids & Signification \\ \midrule
{weight_rows}
\bottomrule
\end{{tabular}}
\end{{center}}

\section{{Protocole d'évaluation}}
\begin{{itemize}}
\item \textbf{{Développement}} : les 4 cas officiels de \texttt{{data/synthetic-dataset}}.
\item \textbf{{Held-out}} : {sp['heldout']['metrics']['n_cases']} cas synthétiques écrits par l'équipe
(\texttt{{data/heldout}}), avec étiquettes dérivées des clauses et committées \emph{{avant}} la première exécution
du pipeline sur ce jeu (commit {esc(label_commit)} ; le banc d'évaluation est ajouté ensuite, commit
{esc(first_code_commit or 'suivant')}). Limite : mêmes auteurs que le code, donc test de couverture des règles et
de robustesse, pas une vérité de terrain indépendante.
\item \textbf{{Perturbations}} : {sp['perturbations']['metrics']['n_cases']} variantes des cas officiels (pièce retirée,
fichier corrompu, date déplacée, montant gonflé, arbitre défaillant), comportement attendu fixé à partir du contrat.
\item \textbf{{Latence}} : {lat['runs']} exécutions ({lat['repeats']} répétitions des cas dev et held-out) après préchauffage,
sur {esc(m['machine']['processor'])}, Python {esc(m['machine']['python'])}.
\end{{itemize}}

\section{{Résultats}}
\begin{{center}}\small
\begin{{tabular}}{{@{{}}lrllll@{{}}}}
\toprule Jeu & Cas & Décision & Routage & Citations requises & Risque fraude \\ \midrule
{split_rows}
\bottomrule
\end{{tabular}}
\end{{center}}

\subsection*{{Cas officiels}}
\begin{{center}}\footnotesize
\begin{{tabular}}{{@{{}}llllrll@{{}}}}
\toprule Dossier & Décision (attendu) & Route & Risque (attendu) & Score & Clauses & OK \\ \midrule
{dev_rows}
\bottomrule
\end{{tabular}}
\end{{center}}

\subsection*{{Écart assumé sur CLM-SYN-004}}
L'étiquette officielle donne un risque faible ; nous obtenons {esc(syn004['fraud_risk'])} ({syn004['fraud_score']:.2f}).
Le devis joint est daté du 2026-11-18, avant la panne déclarée du 2026-11-28, porte sur \og aile avant gauche et
portière avant gauche\fg{{}} et non sur le moteur, et indique 1850\,EUR contre 3100\,EUR déclarés : trois
contradictions matérielles au sens de C-04. Nous n'avons pas ajusté le système pour coller à l'étiquette.
La décision (refus, clause C-02, routage automatique) est correcte : une exclusion n'ouvre aucune indemnité,
les signaux sont seulement consignés pour audit.

\subsection*{{Revue fraude et distribution des scores}}
Positif = route \texttt{{fraud\_review}}. VP {conf['tp']}, FP {conf['fp']}, FN {conf['fn']}, VN {conf['tn']} ;
précision {conf['precision']}, rappel {conf['recall']}, F1 {conf['f1']}. Taux de revue (humaine ou fraude) :
{o['human_or_fraud_review_rate'] * 100:.0f}\,\%. Avec si peu de cas positifs, ces valeurs décrivent ce jeu et ne
mesurent ni les faux positifs sur une population réaliste ni la capacité à détecter une fraude réelle.
{n_zero} dossiers ont un score nul ; les autres :

\begin{{center}}\small
\begin{{tabular}}{{@{{}}lrl@{{}}}}
\toprule Dossier & Score & Route attendue \\ \midrule
{score_rows}
\bottomrule
\end{{tabular}}
\end{{center}}

\subsection*{{Held-out}}
\begin{{center}}\small
\begin{{longtable}}{{@{{}}llllll@{{}}}}
\toprule Dossier & Décision & Route & Risque & État & OK \\ \midrule\endhead
{ho_rows}
\bottomrule
\end{{longtable}}
\end{{center}}

\subsection*{{Perturbations}}
{{\footnotesize
\begin{{longtable}}{{@{{}}l>{{\raggedright\arraybackslash}}p{{4.3cm}}>{{\raggedright\arraybackslash}}p{{3.3cm}}ll@{{}}}}
\toprule Perturbation & Description & Résultat & État & OK \\ \midrule\endhead
{pert_rows}
\bottomrule
\end{{longtable}}}}

\subsection*{{Dossier de démonstration du kit}}
Notre EvidenceStore pour \texttt{{{esc(demo['claim_id'])}}} comparé à \texttt{{expected-evidence-store.json}}.
Décision : {esc(demo['decision'])} / {esc(demo['route'])} -- {esc(demo['explanation'])}
(la police intégrée au dossier n'a pas de dates de validité).
\begin{{center}}\small
\begin{{tabular}}{{@{{}}llll@{{}}}}
\toprule Contrôle & Notre valeur & Attendu & Accord \\ \midrule
{demo_rows}
\bottomrule
\end{{tabular}}
\end{{center}}

\subsection*{{Extraction des champs (exact match)}}
Vérité : valeurs réellement écrites dans chaque pièce (\texttt{{data/heldout/extraction-truth*.json}}).
Les {ex['pieces']} pièces du kit et du held-out suivent un même gabarit ; nous avons donc ajouté
{exv['pieces']} devis aux formats variés, dont la vérité a été committée avant la première exécution.

\begin{{center}}\small
\begin{{tabular}}{{@{{}}lrrr@{{}}}}
\toprule Champ & Kit + held-out & Variantes, 1\textsuperscript{{re}} exécution & Variantes, après correction \\ \midrule
{extr_rows}
\bottomrule
\end{{tabular}}
\end{{center}}
Images : {extr_img}. Erreurs de la première exécution : {first_errs}. Deux d'entre elles étaient
\emph{{silencieuses}} (montant anglais lu 1,25\,EUR au lieu de 1250 ; sous-total HT retenu au lieu du TTC) ;
elles ont été corrigées et sont couvertes par des tests. Les variantes ayant servi à corriger, le score
\og après correction\fg{{}} n'est plus une mesure indépendante.

\section{{Exploitation : latence, coût, pannes}}
Latence par dossier : moyenne {lat['mean_ms']}\,ms, médiane {lat['p50_ms']}\,ms, p95 {lat['p95_ms']}\,ms,
max {lat['max_ms']}\,ms. Coût : {esc(m['cost']['note'])}, soit {m['cost']['estimated_eur_per_claim']}\,EUR par dossier.

\begin{{center}}\small
\begin{{tabular}}[t]{{@{{}}lr@{{}}}}
\toprule Étape & Moyenne (ms) \\ \midrule
{stage_rows}
\bottomrule
\end{{tabular}}\hspace{{1.2cm}}
\begin{{tabular}}[t]{{@{{}}l>{{\raggedright\arraybackslash}}p{{6cm}}@{{}}}}
\toprule Agent & États (tous jeux) \\ \midrule
{state_rows}
\bottomrule
\end{{tabular}}
\end{{center}}

\section{{Limites et risques}}
\begin{{itemize}}
\item \textbf{{Vision}} : \texttt{{red-marker-v1}} segmente les marquages rouges du kit synthétique ; il ne détecte
pas de dommages sur de vraies photos. La vue (avant/arrière/côté) vient du nom de fichier (signalé
\texttt{{view\_source=filename}}). Les seuils de gravité sont calibrés sur les 3 SVG du kit. Suite : détecteur
entraîné sur VehiDE (Apache 2.0) branché via l'interface \texttt{{DamageDetector}}.
\item \textbf{{Documents}} : expressions régulières sur texte ou PDF textuel ; pas d'OCR.
\item \textbf{{Contrat}} : 5 clauses courtes ; renvois, avenants et négations complexes non gérés.
\item \textbf{{Fraude}} : poids et seuils choisis par l'équipe ; risque de faux positifs non mesuré sur une
population réaliste ; ne jamais présenter un score comme une preuve.
\item \textbf{{Évaluation}} : jeux petits et synthétiques ; held-out écrit par les auteurs du code.
\item \textbf{{Non couverts}} : audio, portail de revue, persistance, observabilité en ligne.
\item \textbf{{Données}} : toutes fictives ; aucun secret ni donnée personnelle dans le dépôt.
\end{{itemize}}

\section{{Reproduction}}
\begin{{verbatim}}
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
python -m pytest                      # tests automatisés
python -m vericlaim evaluate          # results/metrics.json + evaluation.md
python scripts/build_report.py        # ce rapport
python scripts/build_slides.py        # slides (docs/presentation_predestinato.pdf)
bash scripts/demo.sh                  # démonstration
\end{{verbatim}}
\end{{document}}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tex = OUT_DIR / "rapport.tex"
    tex.write_text(build(), encoding="utf-8")
    for _ in range(2):
        proc = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", tex.name],
                              cwd=OUT_DIR, capture_output=True, text=True, errors="replace")
        if proc.returncode != 0:
            print(proc.stdout[-3000:])
            raise SystemExit("pdflatex failed")
    shutil.copy(OUT_DIR / "rapport.pdf", PDF)
    for ext in ("aux", "log", "out", "pdf"):
        (OUT_DIR / f"rapport.{ext}").unlink(missing_ok=True)
    print(f"wrote {PDF.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
