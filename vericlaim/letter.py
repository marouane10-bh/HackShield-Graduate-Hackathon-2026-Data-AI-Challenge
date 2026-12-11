"""Output writer: draft letter generated from the validated decision only."""
from __future__ import annotations

from .models import Decision

HEADER = ("VeriClaim Mutual (assureur fictif) - PROJET DE LETTRE, a valider par un gestionnaire.\n"
          "Document genere automatiquement a partir de donnees synthetiques.\n\n")


def draft(decision: Decision) -> str:
    refs = ", ".join(decision.citations)
    if decision.decision == "covered":
        body = (f"Objet : votre dossier {decision.claim_id}\n\nMadame, Monsieur,\n\n"
                f"Nous avons le plaisir de vous informer que votre sinistre est pris en charge. "
                f"Le montant eligible s'eleve a {decision.eligible_amount_eur:g} EUR apres application de la "
                f"franchise prevue a votre contrat.\n\n{decision.explanation}\n")
    elif decision.decision == "not_covered":
        body = (f"Objet : votre dossier {decision.claim_id}\n\nMadame, Monsieur,\n\n"
                f"Apres examen, nous ne sommes pas en mesure de prendre en charge ce sinistre.\n\n"
                f"{decision.explanation}\n\nVous pouvez contester cette position en nous adressant tout "
                f"element complementaire.\n")
    else:
        body = (f"Objet : votre dossier {decision.claim_id}\n\nMadame, Monsieur,\n\n"
                f"Votre dossier est en cours d'examen par un gestionnaire. Aucune decision n'a ete prise a ce "
                f"stade.\n")
        if decision.route == "human_review" and "C-03" in decision.citations:
            body += "\nPour completer votre dossier, merci de nous transmettre les pieces manquantes " \
                    "(devis de reparation et/ou photos du dommage).\n"
    return HEADER + body + f"\nReferences internes : {refs}\n"
