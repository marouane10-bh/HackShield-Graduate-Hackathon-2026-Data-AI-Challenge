# Déroulé de la présentation (7 minutes)

Support principal : [presentation_predestinato.pptx](presentation_predestinato.pptx), 12 diapositives avec notes
d'orateur minutées, générées par `scripts/pptx/build_pptx.js` à partir de `results/`. Une version PDF plus
sobre est aussi disponible : [presentation_predestinato.pdf](presentation_predestinato.pdf), générée par `python scripts/build_slides.py`.
Le tableau ci-dessous suit la version PDF ; les notes de la version PowerPoint suivent le même minutage. Démonstration en direct : `bash scripts/demo.sh`, qui suit le
« Format de démonstration » de [SUBMISSION.md](../SUBMISSION.md).

Avant de commencer : lancer `python -m vericlaim evaluate` pour que les chiffres affichés soient ceux de la
machine de démonstration, puis ouvrir un terminal à la racine du dépôt.

| Temps | Diapositive | À dire | Étape officielle |
|---|---|---|---|
| 0:00 – 0:30 | 1-2. Problème et réponse | Croiser photos, formulaire et devis est long. Une décision d'assurance doit être justifiable. Notre choix : jamais de décision sans preuve citée, et en cas de doute, un humain. | — |
| 0:30 – 1:30 | 3. Architecture | Le coordinateur est du code, pas un LLM. Les spécialistes écrivent dans l'EvidenceStore, et l'arbitre ne lit que cet espace. Chaque panne devient un état observable. | — |
| 1:30 – 2:45 | Démo : `demo.sh`, étapes 1 à 4 | Montrer `claims.json` pour CLM-SYN-003, puis les sorties des spécialistes et l'EvidenceStore (`-v`) avec ses `evidence_id`. | 1, 2, 3 |
| 2:45 – 3:30 | 4. Dossier normal | CLM-SYN-001 : couvert, 1850 − 300 = 1550 EUR, citations C-01 et C-05. Montrer la lettre. | 4 |
| 3:30 – 4:15 | 5. Dossier suspect | CLM-SYN-003 : signaux nommés, revue fraude, « un signal n'est pas une preuve ». | 4 |
| 4:15 – 5:00 | 6. Cas dégradés + démo étape 5 | Photo corrompue : `low_quality`, revue humaine. Arbitre qui invente `ev-invented-proof` : rejeté deux fois, puis repli. Arbitre qui lit une pièce : bloqué. | 5 |
| 5:00 – 5:45 | 7. Traçabilité | Le hook d'audit, puis les trois niveaux du validateur. | — |
| 5:45 – 6:30 | 8. Résultats | 39 cas, extraction 5/8 puis corrigée, latence, coût nul. Le held-out a été écrit par nous. | — |
| 6:30 – 7:00 | 9. Ce que nous assumons | L'écart sur CLM-SYN-004 et les limites de la vision. Puis les questions. | — |

## Réponses préparées (questions de soutenance)

- **Qu'est-ce qui est déterministe, et qu'est-ce qui est probabiliste ?** Tout est déterministe : règles, BM25, seuils et poids fixés à la main. Nous n'avons pas de modèle appris, faute de données étiquetées. Le point d'extension prévu est `DamageDetector`.
- **Comment l'arbitre est-il empêché d'utiliser une pièce brute ?** Il reçoit une copie de l'EvidenceStore, et un hook d'audit bloque toute ouverture de fichier pendant son appel. Montrer `tests/test_traceability.py::test_arbiter_decides_with_raw_pieces_gone`.
- **Comment détectez-vous une citation inventée ?** `vericlaim/citations.py` vérifie l'existence, les identifiants mentionnés dans le texte et la cohérence avec la conclusion. Démonstration : perturbation `invented_citation`.
- **Quels cas doivent obligatoirement aller à un humain ?** Pièce manquante ou inutilisable (C-03), contradiction matérielle ou score ≥ 0,60 (revue fraude, C-04), ambiguïté ou score entre 0,30 et 0,60, police ou période invérifiable, confiance < 0,75, sortie de l'arbitre rejetée.
- **Qu'avez-vous mesuré, et qu'est-ce qui reste non mesuré ?** Voir `results/evaluation.md`. Non mesuré : vraies photos, scans sans OCR, contrats réels, faux positifs de fraude sur une population réaliste.

## Pièges à éviter à l'oral

- Ne jamais dire qu'un score élevé « prouve » une fraude.
- Ne pas présenter le 100 % du held-out comme une performance réelle : ce jeu a été écrit par l'équipe.
- Ne pas dire que l'agent image « reconnaît des dommages » : il repère les marquages rouges du kit synthétique.
