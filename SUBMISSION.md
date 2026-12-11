# Checklist de rendu

## A remettre

- [x] depot lisible avec instructions d'installation ; -> [README.md](README.md), `requirements.txt`
- [x] prototype executable sur au moins un dossier complet ; -> `python -m vericlaim run data/synthetic-dataset`
- [x] schema ou contrat de l'EvidenceStore ; -> `contracts/evidence-store.schema.json` (verifie a chaque dossier) + `vericlaim/models.py`
- [x] au moins une decision avec citations verifiables ; -> `results/example-decision.json`, `results/cases/*/`
- [x] score de fraude et explication des signaux ; -> `vericlaim/fraud.py`, `fraud_signals` de chaque decision
- [x] cas d'erreur ou de revue humaine ; -> 16 perturbations (`vericlaim/perturb.py`), `bash scripts/demo.sh`
- [x] evaluation avec protocole et chiffres ; -> `results/evaluation.md`, `results/metrics.json`, `docs/rapport_final_predestinato.pdf` (rapport final)
- [x] limites, cout, latence et risques ; -> README (Limites), rapport section 7-8
- [x] presentation de 5 a 8 minutes ; -> `docs/presentation_predestinato.pptx` (et version PDF) + deroule minute `docs/PRESENTATION.md` + `scripts/demo.sh` (a repeter a l'oral)
- [x] aucune donnee personnelle ni secret dans le depot. (donnees 100 % synthetiques, aucun `.env`)

## Format de demonstration

1. Presenter le dossier entrant.
2. Montrer les sorties des specialistes.
3. Montrer l'EvidenceStore et les identifiants de preuves.
4. Afficher la decision, les citations et le score de fraude.
5. Executer un cas degrade et expliquer le comportement attendu.

## Questions de soutenance

- Quelle partie est deterministe et quelle partie est probabiliste ?
- Comment empechez-vous l'arbitre d'utiliser une piece brute ?
- Comment detectez-vous une citation inventee ?
- Quels cas doivent obligatoirement etre transmis a un humain ?
- Qu'avez-vous mesure, et quelles erreurs restent non mesurees ?