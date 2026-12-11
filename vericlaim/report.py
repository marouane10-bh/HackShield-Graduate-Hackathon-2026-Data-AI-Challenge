"""Render results/metrics.json as results/evaluation.md (no number typed by hand)."""
from __future__ import annotations

from pathlib import Path


def _r(m: dict) -> str:
    return "-" if m.get("rate") is None else f"{m['ok']}/{m['n']} ({m['rate']:.0%})"


def _mark(v) -> str:
    return "-" if v is None else ("✅" if v else "❌")


def write_markdown(rep: dict, path: Path) -> str:
    L: list[str] = []
    L.append("# Resultats d'evaluation VeriClaim\n")
    L.append(f"Genere automatiquement par `python -m vericlaim evaluate` le {rep['generated_at']} "
             f"(Python {rep['machine']['python']}, {rep['machine']['platform']}).\n")
    L.append("## Synthese par jeu\n")
    L.append("| Jeu | Cas | Tous controles | Decision | Routage | Citations requises | Risque fraude | Montant | Etat attendu |")
    L.append("|---|---:|---|---|---|---|---|---|---|")
    for name, s in list(rep["splits"].items()) + [("**total**", rep["overall"])]:
        m = s["metrics"]
        L.append(f"| {name} | {m['n_cases']} | {_r(m['all_checks_ok'])} | {_r(m['decision_accuracy'])} | "
                 f"{_r(m['route_accuracy'])} | {_r(m['required_citation_recall'])} | {_r(m['fraud_risk_accuracy'])} | "
                 f"{_r(m['eligible_amount_exact'])} | {_r(m['expected_state_match'])} |")
    o = rep["overall"]["metrics"]
    L.append("\n## Tracabilite\n")
    L.append(f"- citations emises : {o['citations_total']} ; existantes dans l'EvidenceStore ou le contrat : "
             f"{o['citations_existing_rate']:.0%}")
    L.append(f"- decisions finales refusees par le validateur : {o['final_decisions_failing_validator']} "
             f"(hors {o['rejected_outputs']} sorties rejetees explicitement : invalid_input ou citation_invalid, "
             "routees en revue humaine)")
    L.append(f"- regenerations de l'arbitre : {o['arbiter_regenerations']}")
    L.append(f"- erreurs de schema EvidenceStore (schema officiel) : {o['schema_errors']}")
    L.append(f"- taux de revue humaine ou fraude : {o['human_or_fraud_review_rate']:.0%}")
    ap, rr = o["automatic_route_precision"], o["review_route_recall"]
    L.append(f"- precision du routage automatique : {ap['correct']}/{ap['predicted']}"
             + (f" ({ap['rate']:.0%})" if ap["rate"] is not None else ""))
    L.append(f"- rappel de la revue (cas qui devaient aller a un humain) : {rr['found']}/{rr['expected']}"
             + (f" ({rr['rate']:.0%})" if rr["rate"] is not None else ""))
    c = rep["overall"]["fraud_review_confusion"]
    L.append("\n## Revue fraude (positif = route `fraud_review`)\n")
    L.append("| | predit fraud_review | predit autre |\n|---|---:|---:|")
    L.append(f"| attendu fraud_review | {c['tp']} | {c['fn']} |\n| attendu autre | {c['fp']} | {c['tn']} |")
    L.append(f"\nPrecision {c['precision']}, rappel {c['recall']}, F1 {c['f1']}. Effectifs tres faibles : "
             "ces chiffres decrivent ce jeu, pas une performance generalisable.\n")
    L.append("Distribution des scores de fraude :\n")
    L.append("| Dossier | Score | Route attendue |\n|---|---:|---|")
    for e in rep["fraud_score_distribution"]:
        L.append(f"| {e['claim_id']} | {e['score']:.3f} | {e['expected_route']} |")
    first = rep.get("extraction_variants_first_run")
    for key, title, note in (
            ("extraction", "pieces du kit et du held-out",
             "Ces devis suivent tous le meme gabarit : ce score ne dit rien de documents reels heterogenes."),
            ("extraction_variants", "devis aux formats varies (apres correction)",
             "Ces 8 variantes ont servi a corriger l'extracteur : elles ne sont plus un test independant.")):
        ex = rep[key]
        L.append(f"\n## Extraction des champs : {title} ({ex['pieces']} pieces, exact match)\n")
        L.append("| Champ | Exact | Total | Taux |\n|---|---:|---:|---:|")
        for k, v in ex["fields"].items():
            L.append(f"| {k} | {v['ok']} | {v['n']} | {v['rate']:.0%} |")
        if ex["errors"]:
            L.append("\nErreurs : " + "; ".join(f"{e['piece']} {e['field']} attendu {e['expected']} obtenu {e['got']}"
                                                for e in ex["errors"]))
        L.append(f"\n{note}")
        if key == "extraction_variants" and first:
            L.append(f"\nPremiere execution, avant correction (commit {first['code_commit']}, {first['recorded_at']}) : "
                     + ", ".join(f"{k} {v['ok']}/{v['n']}" for k, v in first["fields"].items()) + ".")
            for e in first["errors"]:
                L.append(f"- {e['piece'].rsplit('/', 1)[-1]} : {e['field']} attendu {e['expected']}, obtenu {e['got']}")
    lat = rep["latency"]
    L.append(f"\n## Latence ({lat['runs']} executions, {lat['repeats']} repetitions, apres prechauffage)\n")
    L.append(f"Moyenne {lat['mean_ms']} ms, mediane {lat['p50_ms']} ms, p95 {lat['p95_ms']} ms, max {lat['max_ms']} ms.\n")
    L.append("| Etape | Moyenne (ms) |\n|---|---:|")
    for k, v in lat["per_stage_mean_ms"].items():
        L.append(f"| {k} | {v} |")
    L.append(f"\nCout : {rep['cost']['note']} ({rep['cost']['estimated_eur_per_claim']} EUR / dossier).\n")
    L.append("## Etats des agents (tous jeux)\n")
    L.append("| Agent | Etats |\n|---|---|")
    for agent, states in rep["overall"]["agent_states"].items():
        L.append(f"| {agent} | {', '.join(f'{k}: {v}' for k, v in sorted(states.items()))} |")
    for name, s in rep["splits"].items():
        L.append(f"\n## Detail : {name}\n")
        L.append("| Dossier | Decision (attendu) | Route (attendu) | Risque (attendu) | Citations manquantes | Etat | OK |")
        L.append("|---|---|---|---|---|---|---|")
        for r in s["rows"]:
            L.append(f"| {r['claim_id']} | {r['decision']} ({r['expected_decision']}) {_mark(r['decision_ok'])} | "
                     f"{r['route']} ({r['expected_route']}) {_mark(r['route_ok'])} | "
                     f"{r['fraud_risk']} ({r['expected_risk'] or '-'}) {_mark(r['risk_ok'])} | "
                     f"{', '.join(r['missing_citations']) or '-'} | {r['state']} | {_mark(r['all_ok'])} |")
    d = rep["demo_sample_claim"]
    L.append(f"\n## Dossier de demonstration `{d['claim_id']}` vs `expected-evidence-store.json`\n")
    L.append(f"Decision : {d['decision']} / {d['route']} - {d['explanation']}\n")
    L.append("| Controle | Notre valeur | Attendu | Accord |\n|---|---|---|---|")
    for k, v in d["checks"].items():
        L.append(f"| {k} | {v['ours']} | {v['expected']} | {_mark(v['match'])} |")
    text = "\n".join(L) + "\n"
    path.write_text(text, encoding="utf-8")
    return text
