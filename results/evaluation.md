# Resultats d'evaluation VeriClaim

Genere automatiquement par `python -m vericlaim evaluate` le 2026-12-11T21:03:58+00:00 (Python 3.12.3, Linux-6.17.9-76061709-generic-x86_64-with-glibc2.39).

## Synthese par jeu

| Jeu | Cas | Tous controles | Decision | Routage | Citations requises | Risque fraude | Montant | Etat attendu |
|---|---:|---|---|---|---|---|---|---|
| dev | 4 | 4/4 (100%) | 4/4 (100%) | 4/4 (100%) | 4/4 (100%) | 3/4 (75%) | - | - |
| heldout | 19 | 19/19 (100%) | 19/19 (100%) | 19/19 (100%) | 19/19 (100%) | 17/17 (100%) | 5/5 (100%) | 2/2 (100%) |
| perturbations | 16 | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) | - | - | 4/4 (100%) |
| **total** | 39 | 39/39 (100%) | 39/39 (100%) | 39/39 (100%) | 39/39 (100%) | 20/21 (95%) | 5/5 (100%) | 6/6 (100%) |

## Tracabilite

- citations emises : 158 ; existantes dans l'EvidenceStore ou le contrat : 100%
- decisions finales refusees par le validateur : 0 (hors 6 sorties rejetees explicitement : invalid_input ou citation_invalid, routees en revue humaine)
- regenerations de l'arbitre : 3
- erreurs de schema EvidenceStore (schema officiel) : 0
- taux de revue humaine ou fraude : 67%
- precision du routage automatique : 13/13 (100%)
- rappel de la revue (cas qui devaient aller a un humain) : 26/26 (100%)

## Revue fraude (positif = route `fraud_review`)

| | predit fraud_review | predit autre |
|---|---:|---:|
| attendu fraud_review | 5 | 0 |
| attendu autre | 0 | 34 |

Precision 1.0, rappel 1.0, F1 1.0. Effectifs tres faibles : ces chiffres decrivent ce jeu, pas une performance generalisable.

Distribution des scores de fraude :

| Dossier | Score | Route attendue |
|---|---:|---|
| CLM-HO-001 | 0.000 | automatic |
| CLM-HO-002 | 0.000 | automatic |
| CLM-HO-003 | 0.000 | human_review |
| CLM-HO-004 | 0.000 | automatic |
| CLM-HO-005 | 0.000 | automatic |
| CLM-HO-006 | 0.000 | human_review |
| CLM-HO-007 | 0.000 | human_review |
| CLM-HO-012 | 0.000 | automatic |
| CLM-HO-014 | 0.000 | automatic |
| CLM-HO-015 | 0.000 | human_review |
| CLM-HO-016 | 0.000 | human_review |
| CLM-HO-017 | 0.000 | human_review |
| CLM-HO-018 | 0.000 | automatic |
| CLM-SYN-001 | 0.000 | automatic |
| CLM-SYN-001-P-BLANK-IMAGE | 0.000 | human_review |
| CLM-SYN-001-P-CORRUPT-IMAGE | 0.000 | human_review |
| CLM-SYN-001-P-DROP-ESTIMATE | 0.000 | human_review |
| CLM-SYN-001-P-DROP-IMAGE | 0.000 | human_review |
| CLM-SYN-001-P-FLAKY-ARBITER | 0.000 | automatic |
| CLM-SYN-001-P-INVENTED-CITATION | 0.000 | human_review |
| CLM-SYN-001-P-MISSING-FILE | 0.000 | human_review |
| CLM-SYN-001-P-PEEKING-ARBITER | 0.000 | human_review |
| CLM-SYN-001-P-UNKNOWN-POLICY | 0.000 | human_review |
| CLM-SYN-001-P-UNREADABLE-ESTIMATE | 0.000 | human_review |
| CLM-SYN-004-P-EXCLUSION-WITHOUT-ESTIMATE | 0.000 | automatic |
| CLM-HO-009 | 0.100 | human_review |
| CLM-HO-013 | 0.100 | automatic |
| CLM-SYN-002 | 0.150 | human_review |
| CLM-HO-008 | 0.360 | fraud_review |
| CLM-SYN-001-P-INFLATED-AMOUNT | 0.448 | fraud_review |
| CLM-HO-019 | 0.450 | fraud_review |
| CLM-SYN-001-P-DATE-AFTER-ESTIMATE | 0.450 | fraud_review |
| CLM-SYN-001-P-DATE-OUT-OF-PERIOD | 0.450 | automatic |
| CLM-SYN-004 | 0.714 | automatic |
| CLM-SYN-003 | 0.742 | fraud_review |

## Extraction des champs : pieces du kit et du held-out (18 pieces, exact match)

| Champ | Exact | Total | Taux |
|---|---:|---:|---:|
| estimate_amount_eur | 8 | 8 | 100% |
| estimate_date | 8 | 8 | 100% |
| estimate_zone | 8 | 8 | 100% |
| reference | 8 | 8 | 100% |
| image_usable | 9 | 9 | 100% |
| damage_detected | 7 | 7 | 100% |
| missing_amount_flagged | 1 | 1 | 100% |
| document_unreadable_flagged | 1 | 1 | 100% |

Ces devis suivent tous le meme gabarit : ce score ne dit rien de documents reels heterogenes.

## Extraction des champs : devis aux formats varies (apres correction) (8 pieces, exact match)

| Champ | Exact | Total | Taux |
|---|---:|---:|---:|
| estimate_amount_eur | 8 | 8 | 100% |
| estimate_date | 8 | 8 | 100% |
| estimate_zone | 8 | 8 | 100% |
| reference | 8 | 8 | 100% |

Ces 8 variantes ont servi a corriger l'extracteur : elles ne sont plus un test independant.

Premiere execution, avant correction (commit 6b9aff9, 2026-12-11T21:00:32+00:00) : estimate_amount_eur 5/8, estimate_date 8/8, estimate_zone 7/8, reference 8/8.
- v3-en.txt : estimate_amount_eur attendu 1250.0, obtenu 1.25
- v5-net.txt : estimate_amount_eur attendu 980.0, obtenu None
- v6-subtotal.txt : estimate_amount_eur attendu 1200.0, obtenu 1000.0
- v7-pieces.txt : estimate_zone attendu front, obtenu None

## Latence (115 executions, 5 repetitions, apres prechauffage)

Moyenne 15.24 ms, mediane 18.04 ms, p95 25.0 ms, max 35.02 ms.

| Etape | Moyenne (ms) |
|---|---:|
| arbiter | 0.231 |
| citation_validator | 0.031 |
| consistency_auditor | 0.034 |
| contract_reasoner | 0.705 |
| document_agent | 0.59 |
| form_agent | 0.152 |
| fraud_aggregator | 0.016 |
| image_agent | 13.691 |
| letter_writer | 0.004 |
| schema_check | 1.05 |
| specialists_parallel | 14.085 |
| validation | 0.205 |

Cout : pipeline 100% local (CPU) : aucun appel a un service payant (0.0 EUR / dossier).

## Etats des agents (tous jeux)

| Agent | Etats |
|---|---|
| validation | invalid_input: 4, ok: 35 |
| form | invalid_input: 1, ok: 34 |
| image | low_quality: 4, ok: 26 |
| document | extraction_failed: 3, invalid_input: 2, ok: 25 |
| arbiter | citation_invalid: 2, needs_human_review: 20, ok: 13 |

## Detail : dev

| Dossier | Decision (attendu) | Route (attendu) | Risque (attendu) | Citations manquantes | Etat | OK |
|---|---|---|---|---|---|---|
| CLM-SYN-001 | covered (covered) ✅ | automatic (automatic) ✅ | low (low) ✅ | - | ok | ✅ |
| CLM-SYN-002 | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (unknown) ✅ | - | needs_human_review | ✅ |
| CLM-SYN-003 | undetermined (undetermined) ✅ | fraud_review (fraud_review) ✅ | high (high) ✅ | - | needs_human_review | ✅ |
| CLM-SYN-004 | not_covered (not_covered) ✅ | automatic (automatic) ✅ | high (low) ❌ | - | ok | ✅ |

## Detail : heldout

| Dossier | Decision (attendu) | Route (attendu) | Risque (attendu) | Citations manquantes | Etat | OK |
|---|---|---|---|---|---|---|
| CLM-HO-001 | covered (covered) ✅ | automatic (automatic) ✅ | low (low) ✅ | - | ok | ✅ |
| CLM-HO-002 | not_covered (not_covered) ✅ | automatic (automatic) ✅ | low (low) ✅ | - | ok | ✅ |
| CLM-HO-003 | undetermined (undetermined) ✅ | human_review (human_review) ✅ | low (-) - | - | needs_human_review | ✅ |
| CLM-HO-004 | not_covered (not_covered) ✅ | automatic (automatic) ✅ | low (low) ✅ | - | ok | ✅ |
| CLM-HO-005 | covered (covered) ✅ | automatic (automatic) ✅ | low (low) ✅ | - | ok | ✅ |
| CLM-HO-006 | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (unknown) ✅ | - | needs_human_review | ✅ |
| CLM-HO-007 | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (unknown) ✅ | - | needs_human_review | ✅ |
| CLM-HO-008 | undetermined (undetermined) ✅ | fraud_review (fraud_review) ✅ | medium (elevated) ✅ | - | needs_human_review | ✅ |
| CLM-HO-009 | undetermined (undetermined) ✅ | human_review (human_review) ✅ | low (-) - | - | needs_human_review | ✅ |
| CLM-HO-010 | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (unknown) ✅ | - | invalid_input | ✅ |
| CLM-HO-011 | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (unknown) ✅ | - | invalid_input | ✅ |
| CLM-HO-012 | covered (covered) ✅ | automatic (automatic) ✅ | low (low) ✅ | - | ok | ✅ |
| CLM-HO-013 | covered (covered) ✅ | automatic (automatic) ✅ | low (low) ✅ | - | ok | ✅ |
| CLM-HO-014 | not_covered (not_covered) ✅ | automatic (automatic) ✅ | low (low) ✅ | - | ok | ✅ |
| CLM-HO-015 | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (unknown) ✅ | - | needs_human_review | ✅ |
| CLM-HO-016 | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (unknown) ✅ | - | needs_human_review | ✅ |
| CLM-HO-017 | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (unknown) ✅ | - | needs_human_review | ✅ |
| CLM-HO-018 | covered (covered) ✅ | automatic (automatic) ✅ | low (low) ✅ | - | ok | ✅ |
| CLM-HO-019 | undetermined (undetermined) ✅ | fraud_review (fraud_review) ✅ | medium (elevated) ✅ | - | needs_human_review | ✅ |

## Detail : perturbations

| Dossier | Decision (attendu) | Route (attendu) | Risque (attendu) | Citations manquantes | Etat | OK |
|---|---|---|---|---|---|---|
| CLM-SYN-001-P-DROP-ESTIMATE | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | needs_human_review | ✅ |
| CLM-SYN-001-P-DROP-IMAGE | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | needs_human_review | ✅ |
| CLM-SYN-001-P-MISSING-FILE | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | needs_human_review | ✅ |
| CLM-SYN-001-P-CORRUPT-IMAGE | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | needs_human_review | ✅ |
| CLM-SYN-001-P-BLANK-IMAGE | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | needs_human_review | ✅ |
| CLM-SYN-001-P-UNREADABLE-ESTIMATE | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | needs_human_review | ✅ |
| CLM-SYN-001-P-DATE-OUT-OF-PERIOD | not_covered (not_covered) ✅ | automatic (automatic) ✅ | medium (-) - | - | ok | ✅ |
| CLM-SYN-001-P-DATE-AFTER-ESTIMATE | undetermined (undetermined) ✅ | fraud_review (fraud_review) ✅ | medium (-) - | - | needs_human_review | ✅ |
| CLM-SYN-001-P-INFLATED-AMOUNT | undetermined (undetermined) ✅ | fraud_review (fraud_review) ✅ | medium (-) - | - | needs_human_review | ✅ |
| CLM-SYN-001-P-MISSING-FIELD | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | invalid_input | ✅ |
| CLM-SYN-001-P-UNSUPPORTED-TYPE | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | invalid_input | ✅ |
| CLM-SYN-001-P-UNKNOWN-POLICY | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | needs_human_review | ✅ |
| CLM-SYN-004-P-EXCLUSION-WITHOUT-ESTIMATE | not_covered (not_covered) ✅ | automatic (automatic) ✅ | low (-) - | - | ok | ✅ |
| CLM-SYN-001-P-INVENTED-CITATION | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | citation_invalid | ✅ |
| CLM-SYN-001-P-FLAKY-ARBITER | covered (covered) ✅ | automatic (automatic) ✅ | low (-) - | - | ok | ✅ |
| CLM-SYN-001-P-PEEKING-ARBITER | undetermined (undetermined) ✅ | human_review (human_review) ✅ | unknown (-) - | - | citation_invalid | ✅ |

## Dossier de demonstration `CLM-DEMO-001` vs `expected-evidence-store.json`

Decision : undetermined / human_review - Impossible de verifier la periode de validite de la police : transmission a un gestionnaire.

| Controle | Notre valeur | Attendu | Accord |
|---|---|---|---|
| incident_date | 2026-11-17 | 2026-11-17 | ✅ |
| estimate_amount | 1850.0 | 1850 | ✅ |
| left_side_damaged | True | True | ✅ |
| left_side_severity | moderate | moderate | ✅ |
| front_clear | True | True | ✅ |
| rear_clear | True | True | ✅ |
| collision_coverage | True | True | ✅ |
| consistency_status | consistent | consistent | ✅ |
| fraud_level | low | low | ✅ |
