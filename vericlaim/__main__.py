"""Command line interface.

    python -m vericlaim run data/synthetic-dataset [--claim CLM-SYN-001] [--out results/cases]
    python -m vericlaim evaluate [--out results] [--repeats 5]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .contract import ContractIndex
from .loader import InvalidInput, load_cases
from .orchestrator import DEFAULT_CONTRACT, run_case


def _run(args: argparse.Namespace) -> int:
    from .evaluate import write_case

    try:
        cases = load_cases(args.path)
    except InvalidInput as exc:
        print(f"invalid_input: {exc}", file=sys.stderr)
        return 2
    if args.claim:
        cases = [c for c in cases if c.claim_id == args.claim]
        if not cases:
            print(f"claim {args.claim} not found", file=sys.stderr)
            return 2
    index = ContractIndex(args.contract)
    for case in cases:
        r = run_case(case, index)
        d = r.decision
        print(f"{d.claim_id:<14} {d.decision:<13} {d.route:<13} risk={d.fraud_risk:<7} "
              f"score={'-' if d.fraud_score is None else f'{d.fraud_score:.2f}'} "
              f"eligible={'-' if d.eligible_amount_eur is None else f'{d.eligible_amount_eur:g} EUR'} "
              f"state={d.state.value} ({r.total_ms:.0f} ms)")
        print(f"  citations: {', '.join(d.citations) or '-'}")
        print(f"  {d.explanation}")
        if args.verbose and r.store is not None:
            print(r.store.model_dump_json(indent=2))
        if args.out:
            write_case(Path(args.out), r)
    if args.out:
        print(f"\noutputs written to {args.out}/<claim_id>/")
    return 0


def _evaluate(args: argparse.Namespace) -> int:
    from .evaluate import run_all
    from .report import write_markdown

    report = run_all(Path(args.out), repeats=args.repeats)
    md = write_markdown(report, Path(args.out) / "evaluation.md")
    print(md)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vericlaim", description="VeriClaim prototype (synthetic data only)")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="process one or several claims")
    r.add_argument("path", help="claims folder (synthetic-dataset, sample-claim, heldout) or claims file")
    r.add_argument("--claim", help="only this claim_id")
    r.add_argument("--contract", default=str(DEFAULT_CONTRACT))
    r.add_argument("--out", help="write decision/evidence-store/letter/trace per claim")
    r.add_argument("-v", "--verbose", action="store_true", help="print the EvidenceStore")
    r.set_defaults(func=_run)
    e = sub.add_parser("evaluate", help="dev + held-out + perturbations, writes metrics")
    e.add_argument("--out", default="results")
    e.add_argument("--repeats", type=int, default=5, help="timing repetitions per case")
    e.set_defaults(func=_evaluate)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
