#!/usr/bin/env bash
# Demonstration following SUBMISSION.md "Format de demonstration".
# Usage: bash scripts/demo.sh   (from the repository root, venv activated or .venv present)
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-$( [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3 )}
OUT=results/demo
step() { printf '\n\033[1m== %s ==\033[0m\n' "$1"; }

step "1. Dossier entrant (CLM-SYN-003)"
"$PY" -c "import json; print(json.dumps([c for c in json.load(open('data/synthetic-dataset/claims.json')) if c['claim_id']=='CLM-SYN-003'][0], indent=2))"

step "2-4. Specialistes, EvidenceStore, decision, citations, score de fraude"
"$PY" -m vericlaim run data/synthetic-dataset --claim CLM-SYN-003 -v --out "$OUT"

step "Dossier normal (CLM-SYN-001) et projet de lettre"
"$PY" -m vericlaim run data/synthetic-dataset --claim CLM-SYN-001 --out "$OUT"
cat "$OUT/CLM-SYN-001/letter.txt"

step "5. Cas degrade : photo corrompue + arbitre qui invente une citation"
"$PY" - <<'EOF'
import tempfile
from pathlib import Path
from vericlaim import perturb
from vericlaim.loader import load_cases
from vericlaim.orchestrator import run_case

dev = {c.claim_id: c for c in load_cases("data/synthetic-dataset")}
for name in ("corrupt_image", "invented_citation", "peeking_arbiter"):
    p = next(x for x in perturb.PERTURBATIONS if x.name == name)
    tmp = Path(tempfile.mkdtemp())
    case, arb = perturb.build(p, dev, tmp)
    r = run_case(case, None, arb)
    perturb.cleanup(tmp)
    d = r.decision
    print(f"- {p.description}\n  -> {d.decision} / {d.route} / state={d.state.value}")
    print(f"     agents: {[f'{a.agent}:{a.state.value}' for a in r.agent_runs if a.state.value != 'ok']}")
    print(f"     tentatives arbitre: {r.citation_errors}")
    print(f"     {d.explanation}")
EOF
printf '\nSorties : %s/<claim_id>/ (decision.json, evidence-store.json, letter.txt, trace.json)\n' "$OUT"
