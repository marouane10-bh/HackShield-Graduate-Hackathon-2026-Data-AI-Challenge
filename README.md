# VeriClaim — équipe `predestinato`

HackShield Graduate Hackathon 2026 – Data & AI Challenge. Le sujet officiel est décrit dans
[BRIEF.md](BRIEF.md) ; le README d'origine du kit est conservé dans
[docs/KIT_README.md](docs/KIT_README.md).

Ce prototype transforme un dossier de sinistre automobile **synthétique** en dossier de décision traçable.
Il produit :
- une décision de couverture : `covered`, `not_covered` ou `undetermined` ;
- un routage : `automatic`, `human_review` ou `fraud_review` ;
- un score de fraude dont chaque signal est expliqué ;
- des citations vérifiées, qui pointent vers des preuves de l'EvidenceStore et vers les clauses du contrat ;
- un projet de lettre.

Le prototype vise le **niveau intermédiaire** et reprend plusieurs éléments du niveau avancé :
- un arbitre aveugle aux pièces brutes, garanti à l'exécution ;
- les agents spécialistes exécutés en parallèle ;
- un banc de perturbations.

Il est **100 % local**, tourne sur CPU, sans clé API ni service payant.

## Installation

Prérequis : Python ≥ 3.10 et la bibliothèque système cairo, qui sert à rastériser les SVG
(`sudo apt install libcairo2` sur Debian/Ubuntu).

```bash
python3 -m venv .venv
. .venv/bin/activate            # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

Aucun fichier `.env` n'est nécessaire, et aucun secret n'est utilisé.

## Lancer

```bash
# Les 4 cas officiels
python -m vericlaim run data/synthetic-dataset

# Un dossier, avec l'EvidenceStore complet, et les sorties écrites sur disque
python -m vericlaim run data/synthetic-dataset --claim CLM-SYN-003 -v --out results/cases

# Dossier de démonstration du kit, et jeu held-out
python -m vericlaim run data/sample-claim
python -m vericlaim run data/heldout

# Banc complet : dev + held-out + perturbations + latence
# Écrit results/metrics.json, results/evaluation.md, results/example-decision.json et results/cases/
python -m vericlaim evaluate

# Tests automatisés
python -m pytest

# Rapport final PDF et présentation, régénérés depuis results/metrics.json (nécessite pdflatex)
python scripts/build_report.py
python scripts/build_slides.py
# Présentation PowerPoint (nécessite Node.js >= 18)
(cd scripts/pptx && npm install && node build_pptx.js)

# Démonstration de soutenance, suivant le format de SUBMISSION.md
bash scripts/demo.sh
```

Pour chaque dossier, `results/cases/<claim_id>/` contient quatre fichiers :
- `decision.json` ;
- `evidence-store.json`, conforme au schéma officiel ;
- `letter.txt` ;
- `trace.json`, qui donne l'état de chaque agent, les temps par étape et les erreurs de citation à chaque tentative.

## Architecture

```text
claim.json ──► Validation (Pydantic) ──► invalid_input ? ──► revue humaine
                    │
                    ▼
            Orchestrateur déterministe (code, pas de LLM)
                    │
        ┌───────────┼──────────────────────┐
        ▼           ▼  (en parallèle)      ▼
   Agent formulaire  Agent image          Agent document
   (champs + police) (pixels rastérisés)  (texte .txt / .pdf)
        └───────────┴─────────┬────────────┘
                              ▼
                        EvidenceStore  ◄── schéma contracts/evidence-store.schema.json
                              │
             ┌────────────────┼─────────────────┐
             ▼                ▼                 ▼
     Raisonneur contrat  Auditeur de cohérence  Agrégateur de fraude
     (BM25 par clause)   (recoupements)        (signaux nommés)
             └────────────────┼─────────────────┘
                              ▼
          Arbitre aveugle (lit une copie de l'EvidenceStore ; fichiers bloqués)
                              ▼
          Validateur de citations ── invalide ──► régénération (1 fois) ──► citation_invalid → humain
                              ▼
                     Décision + projet de lettre
```

| Module | Rôle |
|---|---|
| `vericlaim/loader.py` | Lit les deux formats de dossier du kit et valide les champs et les types de fichiers (`invalid_input`). |
| `vericlaim/agents/form_agent.py` | Transforme le formulaire et la police en preuves `ev-form-*` et `ev-policy-*`. |
| `vericlaim/agents/image_agent.py` | Rastérise l'image (CairoSVG ou Pillow), contrôle sa qualité (`low_quality`), segmente le dommage, mesure sa surface et sa gravité. |
| `vericlaim/agents/document_agent.py` | Extrait le montant, la date, la zone et la référence d'un devis `.txt` ou `.pdf` (`extraction_failed`). |
| `vericlaim/contract.py` | Découpe le contrat clause par clause, fait une recherche BM25, détermine quelle clause s'applique (`ev-contract-c-xx`). |
| `vericlaim/consistency.py` | Recoupe date, montant, zone et gravité entre formulaire, devis et photos. |
| `vericlaim/fraud.py` | Calcule le score `1 − ∏(1 − wᵢ)` sur des signaux nommés, chacun citant ses preuves. |
| `vericlaim/arbiter.py` | Table de décision ordonnée qui ne lit que l'EvidenceStore. |
| `vericlaim/citations.py` | Validateur à trois niveaux : existence, identifiants dans le texte libre, cohérence avec la conclusion. |
| `vericlaim/orchestrator.py` | Graphe statique, parallélisme, arbitre aveugle, nouvelle tentative, contrôle du schéma. |
| `vericlaim/perturb.py`, `evaluate.py`, `report.py` | Banc d'évaluation et rapport généré automatiquement. |

### États d'erreur, tels que définis dans ARCHITECTURE.md

| État | Déclencheur | Comportement |
|---|---|---|
| `invalid_input` | champ manquant, JSON invalide, type de pièce non supporté (`.docx`, `.exe`) | dossier rejeté explicitement, revue humaine |
| `low_quality` | image impossible à décoder, trop petite ou uniforme | inscrit dans l'EvidenceStore (`ev-image-*-unusable`), revue humaine (C-03) |
| `extraction_failed` | document illisible, ou montant introuvable | inscrit dans l'EvidenceStore (`ev-pdf-*-unusable`), revue humaine (C-03) |
| `citation_invalid` | l'arbitre cite une preuve ou une clause inexistante, ou tente de lire une pièce brute | une nouvelle tentative, puis repli en revue humaine |
| `needs_human_review` | pièce manquante, contradiction, risque moyen ou élevé, confiance < 0,75 | revue humaine ou revue fraude |

Le graphe va toujours jusqu'au bout : chaque panne devient un état observable dans `trace.json`.

## Résultats mesurés

Ces chiffres sont générés par `python -m vericlaim evaluate` ; ils sont détaillés dans
[results/evaluation.md](results/evaluation.md) et [results/metrics.json](results/metrics.json).
Ils proviennent de la dernière exécution, et les latences varient légèrement d'une exécution à l'autre.

| Jeu | Cas | Décision | Routage | Citations requises | Risque de fraude |
|---|---:|---|---|---|---|
| dev (4 cas officiels) | 4 | 4/4 | 4/4 | 4/4 | **3/4** (voir ci-dessous) |
| held-out (équipe) | 19 | 19/19 | 19/19 | 19/19 | 17/17 étiquetés |
| perturbations | 16 | 16/16 | 16/16 | 16/16 | — |

- **Traçabilité.** 100 % des citations émises existent dans l'EvidenceStore ou dans le contrat. Aucune décision finale n'est refusée par le validateur. Aucune erreur de schéma.
- **Arbitre défaillant.** Le cas `invented_citation` est rejeté puis routé en revue humaine. Le cas `flaky_arbiter` est rejeté, puis régénéré et accepté. Le cas `peeking_arbiter` est bloqué par le hook d'audit.
- **Latence.** Environ 15 ms par dossier en moyenne et environ 27 ms au p95, sur un i5-1155G7. La rastérisation des images représente l'essentiel du temps.
- **Coût.** 0 € par dossier : aucun appel à un service externe.
- **Extraction des champs.** La mesure se fait en exact match contre `data/heldout/extraction-truth*.json`. Les 18 pièces du kit et du held-out sont toutes correctes, mais elles suivent un seul gabarit. Sur 8 devis aux formats variés, dont la vérité a été committée avant toute exécution, la **première exécution** a donné **5/8 pour le montant** et **7/8 pour la zone**. Deux de ces erreurs étaient silencieuses : un montant anglais « 1,250.00 » lu comme 1,25 €, et un sous-total HT retenu au lieu du TTC. Après correction, on obtient 8/8. Ces variantes ont servi à corriger : elles ne sont plus un test indépendant. Le score de la première exécution reste figé dans `results/extraction-variants-first-run.json`.

> **Identifiants de commits.** L'historique de la branche a été réécrit le 2026-12-11 pour corriger la mention d'auteur des messages de commit ; le contenu des fichiers et les dates sont inchangés. Les fichiers figés (`results/extraction-variants-first-run.json`, repris dans `results/metrics.json` et `results/evaluation.md`) citent l'ancien identifiant `6b9aff9`, laissé tel quel pour ne pas modifier un résultat enregistré. Correspondance ancien → nouveau : `b93ef94` → `de78e5d` (jeu held-out et étiquettes), `3934939` → `5ddcfaa` (prototype), `cac76e3` → `bc3a83b`, `6b9aff9` → `d899438` (vérité d'extraction et variantes), `f3028a0` → `52efdb2` (correction du lecteur de devis), `034ebd6` → `037fe57`, `26077ab` → `bd42e6d`.

**Ces chiffres ne valent que pour ces données.** Le jeu held-out a été écrit par l'équipe qui a écrit le code ; ses étiquettes ont été committées avant la première exécution (commit `de78e5d`). Il vérifie la couverture des règles et la robustesse. Ce n'est pas une vérité de terrain indépendante, et un 100 % sur 19 cas synthétiques ne prédit rien sur des dossiers réels.

### Écart assumé sur `CLM-SYN-004`

L'étiquette officielle indique un risque de fraude « faible ». Le système renvoie un risque **élevé** (environ 0,71), et nous ne l'avons pas modifié pour qu'il colle à l'étiquette. Le devis joint au dossier présente trois contradictions matérielles au sens de la clause C-04 :
- il est daté du 18/11, avant la panne déclarée du 28/11 ;
- il porte sur « aile avant gauche et portière », et non sur le moteur ;
- il s'élève à 1850 €, contre 3100 € déclarés.

La **décision** reste correcte : `not_covered`, routage automatique, clause C-02. Une exclusion ne donne lieu à aucune indemnité, donc les signaux sont seulement consignés pour audit. Le test `tests/test_official_cases.py::test_004_exclusion_and_documented_fraud_divergence` documente ce choix.

## Livrables

| Livrable | Emplacement |
|---|---|
| Code source | `vericlaim/` |
| Tests | `tests/`, lancés par `python -m pytest` |
| Résultats des cas synthétiques | `results/evaluation.md`, `results/metrics.json`, `results/cases/`, `results/example-decision.json` |
| Rapport final | [docs/rapport_final_predestinato.pdf](docs/rapport_final_predestinato.pdf) |
| Présentation | [docs/presentation_predestinato.pptx](docs/presentation_predestinato.pptx) (12 diapositives, graphiques natifs, notes d'orateur), version PDF Beamer [docs/presentation_predestinato.pdf](docs/presentation_predestinato.pdf), déroulé minuté [docs/PRESENTATION.md](docs/PRESENTATION.md) |
| Checklist officielle | [SUBMISSION.md](SUBMISSION.md) |

## Réponses aux questions de soutenance

- **Qu'est-ce qui est déterministe, et qu'est-ce qui est probabiliste ?** Tout le pipeline est déterministe : règles, BM25 et seuils. Les seules « confiances » sont des valeurs fixées à la main, documentées dans le code. Nous n'avons pas de modèle appris, faute de données étiquetées en nombre suffisant. Le point d'extension prévu est le `DamageDetector` de l'agent image.
- **Comment l'arbitre est-il empêché d'utiliser une pièce brute ?** Il reçoit une copie détachée de l'EvidenceStore. Pendant son appel, un hook d'audit Python (`sys.addaudithook`) lève `BlindnessViolation` à toute ouverture de fichier ou à tout listage de répertoire. Un test supprime les pièces après l'extraction et vérifie que la décision reste identique.
- **Comment une citation inventée est-elle détectée ?** `citations.validate` vérifie trois choses :
  - chaque `ev-*` existe dans l'EvidenceStore ;
  - chaque `C-xx` existe dans le contrat **et** a été récupéré dans l'EvidenceStore ;
  - aucun identifiant inconnu n'apparaît dans le texte de l'explication.

  Il vérifie aussi que les citations correspondent à la conclusion : un `covered` doit citer la date, le montant, la période, la franchise, C-01 et C-05 ; une revue fraude doit citer C-04.
- **Quels cas doivent obligatoirement aller à un humain ?** Les pièces manquantes ou inutilisables (C-03), les contradictions matérielles ou un score ≥ 0,60 (revue fraude, C-04), les ambiguïtés ou un score entre 0,30 et 0,60, une période ou une base contractuelle invérifiable, une police introuvable, une confiance inférieure à 0,75, et toute sortie de l'arbitre rejetée.
- **Qu'avons-nous mesuré, et qu'est-ce qui reste non mesuré ?** Nous avons mesuré la décision, le routage, les citations, le montant et l'état sur 39 cas, ainsi que la latence et les états des agents. Nous n'avons pas mesuré les performances sur de vraies photos (VehiDE non utilisé), sur de vrais PDF scannés (pas d'OCR), sur des contrats réels comportant renvois et avenants, ni le taux de faux positifs de fraude sur une population réaliste.

## Limites, risques et suites

- **Vision.** Le détecteur `red-marker-v1` segmente les zones rouges utilisées par le kit synthétique pour marquer les dommages. Il **ne détecte pas de dommages sur de vraies photos**. La vue (avant, arrière, côté) est déduite du nom du fichier, ce que le champ `view_source=filename` signale, avec une confiance réduite. Prochaine étape : entraîner un détecteur sur VehiDE (licence Apache 2.0) et le brancher via `DamageDetector`.
- **Documents.** L'extraction repose sur des expressions régulières, sur du texte ou des PDF textuels. Il n'y a pas d'OCR pour les scans.
- **Contrat.** Le RAG BM25 fonctionne sur 5 clauses courtes en anglais. Les vocabulaires de règles (`text_rules.py`) sont courts et bilingues FR/EN. Les renvois, les avenants et les négations complexes ne sont pas gérés.
- **Fraude.** Les poids sont des a priori fixés à la main et non appris. Un score élevé signifie « à examiner », jamais « fraude ». Les seuils, notamment l'écart de montant de 10 % ou 25 %, sont des choix d'équipe.
- **Seuils de gravité** des images : calibrés sur les 3 SVG du kit.
- **Pas d'audio, pas de portail de revue, pas de persistance ni de traçage Langfuse.** Les traces sont des fichiers JSON.
- **Données.** Tout est synthétique et fictif. Aucune donnée personnelle, aucun dataset externe redistribué, aucun secret.

## Structure ajoutée par l'équipe

```text
vericlaim/            code du prototype
tests/                tests pytest (4 cas officiels, held-out, 16 perturbations, traçabilité, agents)
data/heldout/         19 cas held-out écrits par l'équipe, avec leurs étiquettes (voir son README)
scripts/              générateur des pièces held-out, script de démonstration
results/              métriques, rapport d'évaluation, sorties par dossier, example-decision.json
docs/                 rapport final PDF, présentation PDF + déroulé (PRESENTATION.md), README d'origine du kit
requirements.txt      dépendances figées
```

Les fichiers du kit officiel (`BRIEF.md`, `ARCHITECTURE.md`, `contracts/`, `data/sample-claim/`,
`data/synthetic-dataset/`…) sont inchangés.
