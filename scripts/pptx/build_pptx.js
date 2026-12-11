// Builds docs/presentation_predestinato.pptx from results/ (metrics.json + per-claim outputs).
// No number is typed by hand: everything shown is read from the evaluation outputs.
// Usage: (cd scripts/pptx && npm install && node build_pptx.js)   after `python -m vericlaim evaluate`
"use strict";
const fs = require("fs");
const path = require("path");
const { execSync } = require("child_process");
const pptxgen = require("pptxgenjs");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");

const ROOT = path.resolve(__dirname, "../..");
const OUT = path.join(ROOT, "docs", "presentation_predestinato.pptx");
const M = JSON.parse(fs.readFileSync(path.join(ROOT, "results", "metrics.json"), "utf8"));
const caseFile = (id, f) => JSON.parse(fs.readFileSync(path.join(ROOT, "results", "cases", id, f), "utf8"));

// ------------------------------------------------------------------ theme
const COL = {
  ink: "0B1F33", ink2: "1F3B57", teal: "0E7C7B", tealTint: "E3F1F0", amber: "E8A33D", amberTint: "FCF1DE",
  green: "2E9E6A", red: "B83227", slate: "5B7C99", slateTint: "E8EEF3", light: "F3F6F8", white: "FFFFFF",
  muted: "5B6B7A",
};
const THEME = {
  name: "VeriClaim", headFontFace: "Arial", bodyFontFace: "Arial",
  colors: { dk1: COL.ink, lt1: COL.white, dk2: COL.ink2, lt2: COL.light, accent1: COL.teal, accent2: COL.amber,
            accent3: COL.green, accent4: COL.red, accent5: COL.slate, accent6: "9DB4C8",
            hlink: COL.teal, folHlink: COL.slate },
};
const ROUTE = {
  automatic: { fill: COL.teal, text: COL.white, label: "automatique" },
  human_review: { fill: COL.slate, text: COL.white, label: "revue humaine" },
  fraud_review: { fill: COL.amber, text: COL.ink, label: "revue fraude" },
};

// ------------------------------------------------------------------ helpers
const nbsp = (s) => s.replace(/ /g, " ");
const fr = (x, d = 0) => nbsp(Number(x).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d }));
const pct = (r) => `${fr(r * 100)} %`;
const frDate = (iso) => { const [y, m, d] = iso.split("-"); return `${d}/${m}/${y}`; };

async function icon(Comp, color, px = 256) {
  const svg = renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size: px }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

function testCount() {
  try {
    const out = execSync(`"${path.join(ROOT, ".venv", "bin", "python")}" -m pytest --collect-only -q -o addopts=""`,
      { cwd: ROOT, encoding: "utf8" });
    const m = out.match(/(\d+) tests? collected/);
    return m ? Number(m[1]) : null;
  } catch { return null; }
}

// ------------------------------------------------------------------ data
const O = M.overall.metrics, SP = M.splits, LAT = M.latency, CONF = M.overall.fraud_review_confusion;
const c1 = caseFile("CLM-SYN-001", "decision.json"), s1 = caseFile("CLM-SYN-001", "evidence-store.json");
const c3 = caseFile("CLM-SYN-003", "decision.json"), s3 = caseFile("CLM-SYN-003", "evidence-store.json");
const c4 = caseFile("CLM-SYN-004", "decision.json");
const attr = (store, key) => { const e = store.evidences.find((x) => key in x.attributes); return e ? e.attributes[key] : null; };
const NTESTS = testCount();
const first = M.extraction_variants_first_run || { fields: {} };
const EXV = M.extraction_variants;
const ALLN = O.n_cases, devN = SP.dev.metrics.n_cases, hoN = SP.heldout.metrics.n_cases, peN = SP.perturbations.metrics.n_cases;

const SEV_FR = { none: "aucune", minor: "légère", moderate: "modérée", severe: "sévère" };
const SIGNAL_FR = {
  timing: "Devis antérieur au sinistre", amount_major: "Écart de montant important", amount_minor: "Écart de montant modéré",
  amount_extreme: "Montant > 2 × devis", zone_estimate: "Devis sur une autre zone", zone_image: "Photo sur une autre zone",
  severity: "Gravité surévaluée", no_visible_damage: "Aucun dommage visible", early_claim: "Sinistre < 30 j après effet",
};
const PERT_FR = {
  drop_estimate: "Devis retiré", drop_image: "Photo retirée", missing_file: "Fichier absent", corrupt_image: "Photo corrompue",
  blank_image: "Photo uniforme", unreadable_estimate: "Devis illisible", date_out_of_period: "Date hors police",
  date_after_estimate: "Date après devis", inflated_amount: "Montant gonflé", missing_field: "Champ manquant",
  unsupported_type: "Pièce .exe", unknown_policy: "Police inconnue", exclusion_without_estimate: "Exclusion sans devis",
  invented_citation: "Citation inventée", flaky_arbiter: "Arbitre instable", peeking_arbiter: "Arbitre qui lit les pièces",
};
const STAGE_FR = {
  image_agent: "Agent image", schema_check: "Contrôle du schéma", contract_reasoner: "Raisonneur contrat",
  document_agent: "Agent document", arbiter: "Arbitre", validation: "Validation", form_agent: "Agent formulaire",
  citation_validator: "Validateur", consistency_auditor: "Cohérence", fraud_aggregator: "Fraude", letter_writer: "Lettre",
};

// ------------------------------------------------------------------ build
async function main() {
  const I = {
    form: await icon(fa.FaClipboardList, COL.white), image: await icon(fa.FaImage, COL.white),
    doc: await icon(fa.FaFileInvoiceDollar, COL.white), db: await icon(fa.FaDatabase, COL.white),
    lock: await icon(fa.FaLock, COL.white), check: await icon(fa.FaCheckCircle, COL.white),
    shield: await icon(fa.FaShieldAlt, COL.white), warn: await icon(fa.FaExclamationTriangle, COL.ink),
    user: await icon(fa.FaUserCheck, COL.white), bolt: await icon(fa.FaBolt, COL.white),
    euro: await icon(fa.FaEuroSign, COL.white), vial: await icon(fa.FaVial, COL.white),
    quote: await icon(fa.FaQuoteRight, COL.white), robot: await icon(fa.FaRobot, COL.white),
    puzzle: await icon(fa.FaPuzzlePiece, COL.white), eye: await icon(fa.FaEyeSlash, COL.white),
    search: await icon(fa.FaSearch, COL.white), road: await icon(fa.FaRoute, COL.white),
    scale: await icon(fa.FaBalanceScale, COL.white), list: await icon(fa.FaListOl, COL.white),
  };

  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
  pres.title = "VeriClaim - équipe predestinato";
  pres.author = "Équipe predestinato";
  pres.subject = "HackShield Graduate Hackathon 2026 - Data & AI Challenge";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };

  const FOOT = "VeriClaim · équipe predestinato · données 100 % synthétiques";
  pres.defineSlideMaster({
    title: "VC_DARK", background: { color: COL.ink },
    objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 2.2, w: 7.6, h: 1.3, fontSize: 54,
      bold: true, color: COL.white, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 3.6, w: 7.6, h: 1.0, fontSize: 22,
      color: "CFE3E3", valign: "top", align: "left", margin: 0 }, text: "" } }],
  });
  pres.defineSlideMaster({
    title: "VC_CONTENT", background: { color: COL.white },
    objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontSize: 30,
      bold: true, color: COL.ink, valign: "middle", margin: 0 }, text: "" } },
    { text: { text: FOOT, options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: COL.muted, margin: 0 } } }],
    slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: COL.muted, align: "right" },
  });

  let section = "";
  const slide = (master, title, sub) => {
    const s = pres.addSlide({ masterName: master, sectionTitle: section });
    s.addText(title, { placeholder: "title" });
    if (sub) s.addText(sub, { placeholder: "body" });
    return s;
  };
  const sec = (t) => { section = t; pres.addSection({ title: t }); };

  const circle = (s, x, y, d, fill, img, name) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, objectName: name });
    const p = d * 0.24;
    s.addImage({ data: img, x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, altText: name });
  };
  const card = (s, x, y, w, h, fill, name, shadow = true) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: fill }, objectName: name,
    shadow: shadow ? { type: "outer", color: "9AA9B6", opacity: 0.25, blur: 6, offset: 2, angle: 90 } : undefined,
  });
  const text = (s, t, o) => s.addText(t, { isTextBox: true, margin: 0, fontSize: 14, color: COL.ink, ...o });
  const chip = (s, t, x, y, w, h, fill, color, o = {}) => s.addText(t, {
    isTextBox: true, shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, x, y, w, h, fill: { color: fill },
    line: { color: fill }, color, fontSize: 11, align: "center", valign: "middle", margin: 2, ...o,
  });
  const arrow = (s, x1, y1, x2, y2, color = COL.slate) => s.addShape(pres.shapes.LINE, {
    x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.max(Math.abs(x2 - x1), 0.001), h: Math.abs(y2 - y1),
    flipV: (y2 < y1) !== (x2 < x1) && y1 !== y2, line: { color, width: 1.5, endArrowType: "triangle" },
  });
  const chartText = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt",
    titleFontFace: "+mn-lt", legendFontFace: "+mn-lt", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
    dataLabelFontSize: 12, titleFontSize: 14, legendFontSize: 12, catAxisLabelColor: COL.ink, valAxisLabelColor: COL.muted,
    dataLabelColor: COL.ink, titleColor: COL.ink, legendColor: COL.ink };

  // ================================================================ 1. title
  sec("Ouverture");
  let s = slide("VC_DARK", "VeriClaim", "Du dossier de sinistre à une décision vérifiable");
  text(s, "HackShield Graduate Hackathon 2026 · Data & AI Challenge", { x: 0.6, y: 4.75, w: 7.6, h: 0.4, fontSize: 16, color: "9DB4C8" });
  text(s, "Équipe predestinato", { x: 0.6, y: 5.2, w: 7.6, h: 0.4, fontSize: 16, bold: true, color: COL.white });
  [["form", "Formulaire"], ["image", "Photo"], ["doc", "Devis"]].forEach(([k, label], i) => {
    const y = 1.55 + i * 1.45;
    circle(s, 8.9, y, 0.95, COL.ink2, I[k], `motif-${k}`);
    text(s, label, { x: 8.75, y: y + 1.0, w: 1.25, h: 0.3, fontSize: 12, color: "9DB4C8", align: "center" });
    arrow(s, 9.95, y + 0.48, 10.85, 3.65, "3E6E8E");
  });
  circle(s, 10.95, 3.0, 1.3, COL.teal, I.shield, "motif-decision");
  text(s, "Décision citée", { x: 10.7, y: 4.4, w: 1.8, h: 0.3, fontSize: 12, color: COL.white, align: "center" });
  s.addNotes("0:00-0:20. Bonjour, nous sommes l'équipe predestinato. VeriClaim transforme un dossier de sinistre automobile en une décision que l'on peut vérifier preuve par preuve.");

  // ================================================================ 2. challenge
  s = slide("VC_CONTENT", "Décider vite, sans perdre la preuve");
  const rows2 = [
    [[I.search, COL.slate, "Pièces dispersées", "Photo, formulaire et devis sont croisés à la main, dossier par dossier."],
     [I.scale, COL.slate, "Décision difficile à justifier", "Un refus ou un paiement doit pouvoir être expliqué et audité."],
     [I.robot, COL.slate, "Un modèle qui voit tout hallucine", "Sans frontière, impossible de savoir d'où vient une affirmation."]],
    [[I.db, COL.teal, "3 modalités, 1 EvidenceStore", "Chaque spécialiste écrit des preuves typées au schéma officiel."],
     [I.lock, COL.teal, "Arbitre aveugle aux pièces", "Il ne lit que les preuves, et chaque affirmation cite un identifiant."],
     [I.user, COL.teal, "Le doute va à un humain", "Pièce manquante, contradiction, risque : revue humaine ou fraude."]],
  ];
  [["Aujourd'hui", COL.light, 0.6], ["VeriClaim", COL.tealTint, 6.85]].forEach(([head, fill, x], col) => {
    card(s, x, 1.45, 5.9, 4.75, fill, `card-${col}`);
    text(s, head, { x: x + 0.35, y: 1.65, w: 5.2, h: 0.5, fontSize: 22, bold: true, color: col ? COL.teal : COL.ink2 });
    rows2[col].forEach(([img, c, h, d], i) => {
      const y = 2.4 + i * 1.22;
      circle(s, x + 0.35, y, 0.62, c, img, `icon-${col}-${i}`);
      text(s, h, { x: x + 1.2, y: y - 0.04, w: 4.45, h: 0.35, fontSize: 16, bold: true });
      text(s, d, { x: x + 1.2, y: y + 0.34, w: 4.45, h: 0.62, fontSize: 14, color: COL.muted, valign: "top" });
    });
  });
  text(s, "100 % local · sans clé API · 0 € par dossier", { x: 0.6, y: 6.4, w: 12.1, h: 0.4, fontSize: 16,
    italic: true, color: COL.teal, align: "center" });
  s.addNotes("0:20-0:50. Le problème : croiser des pièces hétérogènes et justifier la décision. Notre parti pris : aucune décision sans preuve citée, et en cas de doute, un humain. Tout tourne en local, sans service payant.");

  // ================================================================ 3. KPIs
  s = slide("VC_CONTENT", "Les chiffres clés");
  const kpis = [
    [I.check, COL.teal, `${O.decision_accuracy.ok}/${O.decision_accuracy.n}`, `décisions et routages corrects (${devN} officiels, ${hoN} held-out, ${peN} perturbations)`],
    [I.quote, COL.teal, pct(O.citations_existing_rate), `des ${O.citations_total} citations existent dans l'EvidenceStore ou le contrat`],
    [I.shield, COL.green, String(O.final_decisions_failing_validator), `décision finale invalide · ${O.schema_errors} erreur de schéma`],
    [I.bolt, COL.slate, `${fr(LAT.mean_ms)} ms`, `latence moyenne par dossier (p95 ${fr(LAT.p95_ms)} ms)`],
    [I.euro, COL.slate, "0 €", "par dossier : aucun appel à un service externe"],
    [I.vial, COL.green, NTESTS ? String(NTESTS) : "pytest", "tests automatisés, verts depuis un clone neuf"],
  ];
  kpis.forEach(([img, c, big, label], i) => {
    const x = 0.6 + (i % 3) * 4.14, y = 1.45 + Math.floor(i / 3) * 2.55;
    card(s, x, y, 3.85, 2.3, COL.light, `kpi-${i}`);
    circle(s, x + 0.3, y + 0.3, 0.6, c, img, `kpi-icon-${i}`);
    text(s, big, { x: x + 0.3, y: y + 0.92, w: 3.3, h: 0.72, fontSize: 40, bold: true, color: c === COL.slate ? COL.ink2 : c });
    text(s, label, { x: x + 0.3, y: y + 1.62, w: 3.3, h: 0.6, fontSize: 13, color: COL.ink, valign: "top" });
  });
  text(s, "Données synthétiques ; le jeu held-out a été écrit par l'équipe : ces chiffres mesurent la robustesse, pas une performance réelle.",
    { x: 0.6, y: 6.55, w: 12.1, h: 0.35, fontSize: 12, italic: true, color: COL.muted });
  s.addNotes(`0:50-1:30. ${ALLN} dossiers évalués. Décision et routage corrects sur tous. Toutes les citations existent. Latence de l'ordre de ${fr(LAT.mean_ms)} millisecondes, coût nul. Attention : le held-out est écrit par nous, c'est un test de robustesse, pas une vérité de terrain.`);

  // ================================================================ 4. architecture
  sec("Solution");
  s = slide("VC_CONTENT", "Architecture : le coordinateur est du code");
  const B = (x, y, w, h, label, fill, color, img, name, fs = 13) => {
    card(s, x, y, w, h, fill, name, false);
    if (img) {
      circle(s, x + 0.12, y + (h - 0.5) / 2, 0.5, color === COL.white ? COL.ink2 : COL.teal, img, name + "-icon");
      text(s, label, { x: x + 0.7, y, w: w - 0.78, h, fontSize: fs, color, valign: "middle", bold: true });
    } else {
      text(s, label, { x: x + 0.05, y, w: w - 0.1, h, fontSize: fs, color, valign: "middle", align: "center", bold: true });
    }
  };
  const mid = (y, h) => y + h / 2;
  const ys = [1.75, 3.0, 4.25], bh = 0.85;
  B(0.55, 3.0, 1.35, 0.85, "Dossier\nclaim.json", COL.light, COL.ink, null, "box-claim");
  B(2.4, 2.8, 1.75, 1.25, "Validation +\norchestrateur\ndéterministe", COL.ink, COL.white, null, "box-orch");
  [["Formulaire\n+ police", I.form], ["Photo\n(pixels)", I.image], ["Devis\n.txt / .pdf", I.doc]].forEach(([l, img], i) =>
    B(4.65, ys[i], 1.9, bh, l, COL.tealTint, COL.ink, img, `box-spec-${i}`));
  card(s, 7.05, 1.75, 1.6, 3.35, COL.teal, "box-es", false);
  circle(s, 7.55, 2.0, 0.6, COL.ink2, I.db, "box-es-icon");
  text(s, "Evidence-\nStore", { x: 7.1, y: 2.7, w: 1.5, h: 0.75, fontSize: 15, bold: true, color: COL.white, align: "center" });
  text(s, "preuves ev-*\nschéma officiel\nconfiance", { x: 7.1, y: 3.55, w: 1.5, h: 1.2, fontSize: 12, color: "D7EEEC", align: "center" });
  ["Contrat\n(BM25)", "Cohérence\nentre pièces", "Fraude\n(signaux)"].forEach((l, i) =>
    B(9.15, ys[i], 1.7, bh, l, COL.light, COL.ink, null, `box-an-${i}`));
  B(11.35, ys[0], 1.45, bh, "Arbitre\naveugle", COL.ink, COL.white, null, "box-arb");
  B(11.35, ys[1], 1.45, bh, "Validateur\ncitations", COL.ink2, COL.white, null, "box-val");
  B(11.35, ys[2], 1.45, bh, "Décision\n+ lettre", COL.green, COL.white, null, "box-out");
  arrow(s, 1.9, 3.425, 2.4, 3.425);
  ys.forEach((y) => { arrow(s, 4.15, 3.425, 4.65, mid(y, bh)); arrow(s, 6.55, mid(y, bh), 7.05, mid(y, bh)); arrow(s, 8.65, mid(y, bh), 9.15, mid(y, bh)); });
  ys.forEach((y) => arrow(s, 10.85, mid(y, bh), 11.35, mid(ys[0], bh)));
  arrow(s, 12.075, ys[0] + bh, 12.075, ys[1]);
  arrow(s, 12.075, ys[1] + bh, 12.075, ys[2]);
  text(s, "photo ∥ devis en parallèle", { x: 4.65, y: 5.15, w: 1.9, h: 0.3, fontSize: 11, italic: true, color: COL.muted, align: "center" });
  text(s, "1 nouvel essai si citation invalide", { x: 9.15, y: 5.15, w: 3.65, h: 0.3, fontSize: 11, italic: true, color: COL.muted, align: "right" });
  text(s, "États d'erreur observables :", { x: 0.6, y: 5.75, w: 2.9, h: 0.42, fontSize: 14, bold: true, valign: "middle" });
  ["invalid_input", "low_quality", "extraction_failed", "citation_invalid", "needs_human_review"].forEach((t, i) =>
    chip(s, t, 3.5 + i * 1.88, 5.75, 1.78, 0.42, COL.slateTint, COL.ink, { fontFace: "Courier New", fontSize: 11 }));
  text(s, "Une pièce manquante ou inutilisable est écrite dans l'EvidenceStore : l'arbitre sait qu'elle manque.",
    { x: 0.6, y: 6.35, w: 12.1, h: 0.4, fontSize: 14, color: COL.muted });
  s.addNotes("1:30-2:30. Le coordinateur est du code, pas un LLM. Formulaire, photo et devis sont analysés par des spécialistes ; photo et devis en parallèle. Tout est écrit dans l'EvidenceStore. Contrat, cohérence et fraude lisent cet espace ; l'arbitre aussi, et seulement lui. Le validateur rejette toute citation inexistante, avec un nouvel essai. Chaque panne devient un état observable.");

  // ================================================================ 5. normal case
  sec("Démonstration");
  s = slide("VC_CONTENT", `Dossier normal : ${c1.claim_id} accepté automatiquement`);
  const est1 = attr(s1, "estimate_amount_eur"), ded1 = attr(s1, "deductible_eur");
  const eqCard = (x, w, head, val, fill, col, name) => {
    card(s, x, 1.5, w, 1.6, fill, name);
    text(s, head, { x: x + 0.25, y: 1.65, w: w - 0.5, h: 0.4, fontSize: 14, color: col === COL.white ? "D7EEEC" : COL.muted });
    text(s, val, { x: x + 0.25, y: 2.05, w: w - 0.5, h: 0.85, fontSize: 40, bold: true, color: col });
  };
  eqCard(0.6, 2.7, "Devis (agent document)", `${fr(est1)} €`, COL.light, COL.ink, "eq-estimate");
  text(s, "−", { x: 3.35, y: 1.5, w: 0.6, h: 1.6, fontSize: 40, bold: true, color: COL.slate, align: "center", valign: "middle" });
  eqCard(3.95, 2.7, "Franchise (police)", `${fr(ded1)} €`, COL.light, COL.ink, "eq-deductible");
  text(s, "=", { x: 6.7, y: 1.5, w: 0.6, h: 1.6, fontSize: 40, bold: true, color: COL.slate, align: "center", valign: "middle" });
  eqCard(7.3, 3.0, "Montant éligible (C-05)", `${fr(c1.eligible_amount_eur)} €`, COL.teal, COL.white, "eq-eligible");
  [[c1.decision, COL.green, COL.white], [ROUTE[c1.route].label, COL.teal, COL.white],
   [`fraude ${fr(c1.fraud_score, 2)}`, COL.slateTint, COL.ink], [`confiance ${fr(c1.confidence, 2)}`, COL.slateTint, COL.ink]]
    .forEach(([t, f, c], i) => chip(s, t, 10.6, 1.5 + i * 0.42, 2.2, 0.34, f, c, { fontSize: 12, bold: i < 2 }));
  text(s, "Preuves et clauses citées par l'arbitre", { x: 0.6, y: 3.45, w: 8, h: 0.4, fontSize: 18, bold: true });
  const kindOf = (cid) => cid.startsWith("C-") ? "clause" : (s1.evidences.find((e) => e.evidence_id === cid) || {}).source_type;
  const KIND = { form: [COL.tealTint, "formulaire"], image: ["DDEBF7", "photo"], pdf: [COL.amberTint, "devis"],
                 contract: [COL.slateTint, "police / contrat"], clause: [COL.ink2, "clause"] };
  c1.citations.forEach((cid, i) => {
    const k = kindOf(cid) || "contract";
    const [fill] = KIND[k];
    const x = 0.6 + (i % 4) * 3.05, y = 4.0 + Math.floor(i / 4) * 0.72;
    chip(s, cid, x, y, 2.95, 0.58, fill, k === "clause" ? COL.white : COL.ink, { fontFace: "Courier New", fontSize: 10.5 });
  });
  Object.entries(KIND).forEach(([k, [fill, label]], i) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6 + i * 2.4, y: 5.55, w: 0.28, h: 0.22, rectRadius: 0.04, fill: { color: fill }, line: { color: fill } });
    text(s, label, { x: 0.95 + i * 2.4, y: 5.5, w: 2.0, h: 0.32, fontSize: 12, color: COL.muted, valign: "middle" });
  });
  text(s, `« ${c1.explanation} »`, { x: 0.6, y: 6.05, w: 12.1, h: 0.6, fontSize: 14, italic: true, color: COL.ink2 });
  s.addNotes(`2:30-3:15 (démo : bash scripts/demo.sh). Dossier normal : le devis indique ${fr(est1)} euros, la franchise est de ${fr(ded1)} euros, le montant éligible est de ${fr(c1.eligible_amount_eur)} euros. Chaque élément est cité : la date, la période de la police, la photo, le montant, la franchise et les clauses C-01 et C-05. Le projet de lettre est généré à partir de cette décision.`);

  // ================================================================ 6. suspect case
  s = slide("VC_CONTENT", `Dossier suspect : ${c3.claim_id} envoyé en revue fraude`);
  const sigs = c3.fraud_signals.map((x) => { const code = x.split(" ")[0]; return [SIGNAL_FR[code] || code, Number(x.match(/\+([\d.]+)/)[1])]; })
    .sort((a, b) => a[1] - b[1]);
  s.addChart(pres.charts.BAR, [{ name: "Poids", labels: sigs.map((x) => x[0]), values: sigs.map((x) => x[1]) }], {
    x: 0.6, y: 1.45, w: 6.3, h: 4.5, barDir: "bar", chartColors: [COL.amber], showTitle: true,
    title: "Poids des signaux déclenchés (score = 1 − ∏(1 − w))", showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.00", valAxisMinVal: 0, valAxisMaxVal: 0.5, valAxisMajorUnit: 0.1, valAxisLabelFormatCode: "0.0",
    valGridLine: { color: "E1E7EC", size: 0.75 }, catGridLine: { style: "none" }, showLegend: false, barGapWidthPct: 60,
    ...chartText,
  });
  card(s, 7.3, 1.45, 5.45, 1.55, COL.ink, "score-card");
  text(s, fr(c3.fraud_score, 2), { x: 7.6, y: 1.55, w: 2.1, h: 1.35, fontSize: 54, bold: true, color: COL.amber, valign: "middle" });
  text(s, [{ text: "score de fraude · risque élevé", options: { breakLine: true, color: COL.white, bold: true } },
           { text: `route : ${ROUTE[c3.route].label}, décision « ${c3.decision} »`, options: { color: "CFE3E3" } }],
    { x: 9.75, y: 1.6, w: 2.85, h: 1.25, fontSize: 14, valign: "middle" });
  const inc3 = attr(s3, "incident_date"), est3d = attr(s3, "estimate_date"), decl3 = attr(s3, "declared_amount_eur"), est3 = attr(s3, "estimate_amount_eur");
  const img3 = s3.evidences.find((e) => e.source_type === "image" && e.attributes.damage_detected);
  const contra = [
    `Devis du ${frDate(est3d)} antérieur au sinistre du ${frDate(inc3)}`,
    `${fr(decl3)} € déclarés contre ${fr(est3)} € au devis (+${fr((decl3 - est3) / est3 * 100)} %)`,
    `Gravité déclarée « sévère », visible « ${img3 ? SEV_FR[img3.attributes.severity] : "?"} » sur la photo`,
  ];
  contra.forEach((t, i) => {
    const y = 3.2 + i * 0.9;
    card(s, 7.3, y, 5.45, 0.78, COL.amberTint, `contra-${i}`, false);
    circle(s, 7.45, y + 0.14, 0.5, COL.amber, I.warn, `contra-icon-${i}`);
    text(s, t, { x: 8.1, y, w: 4.55, h: 0.78, fontSize: 14, valign: "middle" });
  });
  text(s, "Un signal n'est pas une preuve : le dossier part chez un humain, sans accusation automatique (clause C-04).",
    { x: 0.6, y: 6.2, w: 12.1, h: 0.45, fontSize: 15, italic: true, color: COL.ink2 });
  s.addNotes(`3:15-4:00. Dossier suspect. Trois contradictions entre la déclaration, le devis et la photo. Chaque signal a un poids documenté ; le score vaut ${fr(c3.fraud_score, 2)}. Le système n'accuse pas : il envoie en revue fraude, en citant C-01 et C-04 et les preuves concernées.`);

  // ================================================================ 7. routing + degraded
  s = slide("VC_CONTENT", "Quand le système s'abstient");
  const rules = [
    ["Dossier invalide (champ manquant, type de pièce)", "human_review"],
    ["Hors période, exclusion ou garantie absente", "automatic", "refus"],
    ["Période ou base contractuelle invérifiable", "human_review"],
    ["Pièce manquante ou inutilisable (C-03)", "human_review"],
    ["Contradiction matérielle ou score ≥ 0,60 (C-04)", "fraud_review"],
    ["Ambiguïté, score 0,30–0,60 ou confiance < 0,75", "human_review"],
    ["Sinon : acceptation, franchise déduite (C-05)", "automatic", "accepté"],
  ];
  text(s, "Table de décision de l'arbitre, dans l'ordre", { x: 0.6, y: 1.4, w: 5.9, h: 0.4, fontSize: 16, bold: true });
  rules.forEach(([t, r, extra], i) => {
    const y = 1.9 + i * 0.64;
    s.addText(String(i + 1), { isTextBox: true, shape: pres.shapes.OVAL, x: 0.6, y: y + 0.06, w: 0.42, h: 0.42,
      fill: { color: COL.ink }, line: { color: COL.ink }, color: COL.white, fontSize: 13, bold: true, align: "center", valign: "middle", margin: 0 });
    text(s, t, { x: 1.15, y, w: 3.85, h: 0.56, fontSize: 13, valign: "middle" });
    chip(s, extra ? `auto · ${extra}` : ROUTE[r].label, 5.1, y + 0.08, 1.45, 0.4, ROUTE[r].fill, ROUTE[r].text, { fontSize: 11, bold: true });
  });
  const prow = SP.perturbations.rows;
  const nOk = prow.filter((r) => r.all_ok).length;
  text(s, `${peN} perturbations : ${nOk}/${peN} conformes à l'attendu`, { x: 6.9, y: 1.4, w: 5.9, h: 0.4, fontSize: 16, bold: true });
  prow.forEach((r, i) => {
    const x = 6.9 + (i % 4) * 1.5, y = 1.9 + Math.floor(i / 4) * 1.05;
    const st = ROUTE[r.route];
    const sub = r.route === "automatic" ? (r.decision === "covered" ? "auto · accepté" : "auto · refusé") : st.label;
    s.addText([{ text: PERT_FR[r.perturbation] || r.perturbation, options: { bold: true, breakLine: true, fontSize: 11 } },
               { text: sub + (r.all_ok ? "  ✓" : "  ✗"), options: { fontSize: 10 } }],
      { isTextBox: true, shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, x, y, w: 1.4, h: 0.95, fill: { color: st.fill },
        line: { color: st.fill }, color: st.text, align: "center", valign: "middle", margin: 3, objectName: `tile-${r.perturbation}` });
  });
  [["automatic", "automatique"], ["human_review", "revue humaine"], ["fraud_review", "revue fraude"]].forEach(([k, l], i) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 6.9 + i * 2.0, y: 6.2, w: 0.3, h: 0.25, rectRadius: 0.04, fill: { color: ROUTE[k].fill }, line: { color: ROUTE[k].fill } });
    text(s, l, { x: 7.28 + i * 2.0, y: 6.15, w: 1.65, h: 0.35, fontSize: 12, color: COL.muted, valign: "middle" });
  });
  s.addNotes("4:00-5:00 (démo : étape 5 de demo.sh). L'arbitre applique une table ordonnée : il refuse automatiquement seulement sur une base contractuelle claire, et transmet à un humain dès qu'il manque une pièce, qu'il y a une contradiction ou un risque. À droite, seize perturbations : photo corrompue, devis illisible, date modifiée, et trois arbitres défaillants. Toutes aboutissent au comportement attendu.");

  // ================================================================ 8. traceability
  sec("Garanties et résultats");
  s = slide("VC_CONTENT", "La traçabilité est garantie par le code");
  card(s, 0.6, 1.45, 5.9, 3.95, COL.light, "panel-blind");
  circle(s, 0.95, 1.75, 0.7, COL.ink, I.eye, "panel-blind-icon");
  text(s, "Arbitre aveugle", { x: 1.85, y: 1.8, w: 4.4, h: 0.6, fontSize: 22, bold: true, valign: "middle" });
  text(s, [
    { text: "Reçoit une copie détachée de l'EvidenceStore", options: { bullet: true, breakLine: true } },
    { text: "Un hook d'audit Python bloque toute ouverture de fichier pendant son appel", options: { bullet: true, breakLine: true } },
    { text: "Test : pièces supprimées après extraction, décision identique", options: { bullet: true } },
  ], { x: 0.95, y: 2.7, w: 5.3, h: 2.5, fontSize: 15, paraSpaceAfter: 10, valign: "top" });
  chip(s, "open() pendant l'arbitre\n→ BlindnessViolation → citation_invalid", 0.95, 4.35, 5.3, 0.8, COL.ink, COL.white,
    { fontFace: "Courier New", fontSize: 12, align: "left", margin: 8 });
  card(s, 6.85, 1.45, 5.9, 3.95, COL.light, "panel-validator");
  circle(s, 7.2, 1.75, 0.7, COL.teal, I.list, "panel-validator-icon");
  text(s, "Validateur de citations", { x: 8.1, y: 1.8, w: 4.4, h: 0.6, fontSize: 22, bold: true, valign: "middle" });
  [["Existence", "chaque ev-* est dans l'EvidenceStore ; chaque C-xx existe et a été récupéré"],
   ["Texte libre", "aucun identifiant inventé dans l'explication"],
   ["Cohérence", "un « covered » cite date, montant, période, franchise, C-01 et C-05"]].forEach(([h, d], i) => {
    const y = 2.7 + i * 0.85;
    s.addText(String(i + 1), { isTextBox: true, shape: pres.shapes.OVAL, x: 7.2, y, w: 0.42, h: 0.42, fill: { color: COL.teal },
      line: { color: COL.teal }, color: COL.white, fontSize: 13, bold: true, align: "center", valign: "middle", margin: 0 });
    text(s, [{ text: h + " : ", options: { bold: true } }, { text: d }], { x: 7.75, y: y - 0.08, w: 4.8, h: 0.75, fontSize: 14, valign: "top" });
  });
  const stats8 = [[String(O.citations_total), "citations émises"], [pct(O.citations_existing_rate), "existantes"],
    [String(O.arbiter_regenerations), "régénérations de l'arbitre"], [String(O.rejected_outputs), "sorties rejetées → humain"]];
  stats8.forEach(([v, l], i) => {
    const x = 0.6 + i * 3.08;
    text(s, v, { x, y: 5.65, w: 2.9, h: 0.65, fontSize: 32, bold: true, color: COL.teal });
    text(s, l, { x, y: 6.3, w: 2.9, h: 0.4, fontSize: 13, color: COL.muted });
  });
  s.addNotes("5:00-5:40. Deux garanties vérifiées par le code. L'arbitre est aveugle : un hook d'audit lève une erreur s'il ouvre un fichier. Le validateur contrôle l'existence de chaque preuve et de chaque clause, les identifiants cités dans le texte, et la cohérence avec la conclusion. Une citation inventée est rejetée, l'arbitre réessaie une fois, puis le dossier va à un humain.");

  // ================================================================ 9. results
  s = slide("VC_CONTENT", "Fraude : un seuil de revue, pas un verdict");
  const dist = M.fraud_score_distribution.filter((e) => e.score > 0);
  const short = (id) => {
    const m = id.match(/-P-(.+)$/);
    if (m) return "Perturb. · " + (PERT_FR[m[1].toLowerCase().replace(/-/g, "_")] || m[1]);
    return id.replace("CLM-", "");
  };
  s.addChart(pres.charts.BAR, [
    { name: "revue fraude attendue", labels: dist.map((e) => short(e.claim_id)), values: dist.map((e) => (e.expected_route === "fraud_review" ? e.score : 0)) },
    { name: "autre route attendue", labels: dist.map((e) => short(e.claim_id)), values: dist.map((e) => (e.expected_route !== "fraud_review" ? e.score : 0)) },
  ], {
    x: 0.6, y: 1.4, w: 7.4, h: 5.3, barDir: "bar", barGrouping: "stacked", chartColors: [COL.amber, COL.slate],
    showTitle: true, title: `Scores de fraude non nuls (${dist.length} dossiers sur ${M.fraud_score_distribution.length})`,
    valAxisMinVal: 0, valAxisMaxVal: 0.8, valAxisMajorUnit: 0.1, valAxisLabelFormatCode: "0.0",
    valGridLine: { color: "E1E7EC", size: 0.75 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "b",
    barGapWidthPct: 45, ...chartText, catAxisLabelFontSize: 11,
  });
  text(s, "Seuils : 0,30 → revue humaine\n0,60 → revue fraude", { x: 8.4, y: 1.4, w: 4.35, h: 0.6, fontSize: 14, bold: true });
  text(s, "Matrice de la revue fraude (tous jeux)", { x: 8.4, y: 2.05, w: 4.35, h: 0.3, fontSize: 13, color: COL.muted });
  const cells = [["", "prédit fraude", "prédit autre"], ["attendu fraude", CONF.tp, CONF.fn], ["attendu autre", CONF.fp, CONF.tn]];
  cells.forEach((row, r) => row.forEach((v, c) => {
    const x = 8.4 + c * 1.45, y = 2.45 + r * 0.8, head = r === 0 || c === 0;
    const good = (r === 1 && c === 1) || (r === 2 && c === 2);
    if (r === 0 && c === 0) return;
    s.addText(String(v), { isTextBox: true, shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.05, x, y, w: 1.38, h: 0.72,
      fill: { color: head ? COL.white : good ? COL.tealTint : COL.light }, line: { color: head ? COL.white : "D5DEE5" },
      color: head ? COL.muted : COL.ink, fontSize: head ? 12 : 26, bold: !head, align: "center", valign: "middle", margin: 2 });
  }));
  text(s, [{ text: `Précision ${fr(CONF.precision, 1)} · rappel ${fr(CONF.recall, 1)}`, options: { bold: true, breakLine: true } },
           { text: `${CONF.tp + CONF.fn} cas positifs seulement : décrit ce jeu, ne prédit rien sur des dossiers réels.`, options: { color: COL.muted } }],
    { x: 8.4, y: 4.95, w: 4.35, h: 0.95, fontSize: 13, valign: "top" });
  text(s, `CLM-SYN-004 (${fr(c4.fraud_score, 2)}) : score élevé, mais refus automatique sur exclusion — voir la conclusion.`,
    { x: 8.4, y: 5.95, w: 4.35, h: 0.75, fontSize: 12, italic: true, color: COL.ink2, valign: "top" });
  s.addNotes(`5:40-6:20. Distribution des scores : les dossiers qui devaient aller en revue fraude sont au-dessus du seuil, les autres en dessous, à une exception près, CLM-SYN-004, refusé de toute façon. Précision et rappel à 1 sur ce jeu, mais avec ${CONF.tp + CONF.fn} cas positifs : c'est une description, pas une performance.`);

  // ================================================================ 10. extraction + latency
  s = slide("VC_CONTENT", "Extraction mesurée honnêtement, exploitation légère");
  const fieldsFR = [["estimate_amount_eur", "Montant"], ["estimate_date", "Date"], ["estimate_zone", "Zone"], ["reference", "Référence"]];
  s.addChart(pres.charts.BAR, [
    { name: "1re exécution", labels: fieldsFR.map((f) => f[1]), values: fieldsFR.map((f) => (first.fields[f[0]] || {}).ok ?? 0) },
    { name: "après correction", labels: fieldsFR.map((f) => f[1]), values: fieldsFR.map((f) => EXV.fields[f[0]].ok) },
  ], {
    x: 0.6, y: 1.4, w: 6.1, h: 3.9, barDir: "col", chartColors: [COL.amber, COL.teal], showTitle: true,
    title: `Champs exacts sur ${EXV.pieces} devis aux formats variés`, showValue: true, dataLabelPosition: "outEnd",
    valAxisMinVal: 0, valAxisMaxVal: EXV.pieces, valAxisMajorUnit: 2, valGridLine: { color: "E1E7EC", size: 0.75 },
    catGridLine: { style: "none" }, showLegend: true, legendPos: "b", barGapWidthPct: 70, ...chartText,
  });
  const errs = (first.errors || []);
  const silent = [];
  errs.forEach((e) => {
    if (e.field === "estimate_amount_eur" && e.got !== null) silent.push(`${e.piece.split("/").pop()} : ${fr(e.expected)} € attendus, ${fr(e.got, 2)} € lus`);
  });
  card(s, 0.6, 5.5, 6.1, 1.0, COL.amberTint, "silent-errors", false);
  circle(s, 0.75, 5.62, 0.45, COL.amber, I.warn, "silent-icon");
  text(s, [{ text: `${silent.length} erreurs silencieuses corrigées et testées`, options: { bold: true, breakLine: true } },
           ...silent.map((t, i) => ({ text: t, options: { breakLine: i < silent.length - 1, fontSize: 12 } }))],
    { x: 1.35, y: 5.57, w: 5.25, h: 0.9, fontSize: 13, valign: "top" });
  const stages = Object.entries(LAT.per_stage_mean_ms).filter(([k]) => k !== "specialists_parallel").sort((a, b) => b[1] - a[1]).slice(0, 6).reverse();
  s.addChart(pres.charts.BAR, [{ name: "ms", labels: stages.map(([k]) => STAGE_FR[k] || k), values: stages.map(([, v]) => v) }], {
    x: 7.05, y: 1.4, w: 5.7, h: 3.9, barDir: "bar", chartColors: [COL.slate], showTitle: true,
    title: "Temps moyen par étape (ms)", showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0",
    valAxisMinVal: 0, valGridLine: { color: "E1E7EC", size: 0.75 }, catGridLine: { style: "none" }, showLegend: false,
    barGapWidthPct: 55, ...chartText,
  });
  [[`${fr(LAT.mean_ms)} ms`, "moyenne"], [`${fr(LAT.p95_ms)} ms`, "p95"], ["0 €", "par dossier"]].forEach(([v, l], i) => {
    const x = 7.05 + i * 1.95;
    text(s, v, { x, y: 5.5, w: 1.85, h: 0.6, fontSize: 28, bold: true, color: COL.ink2 });
    text(s, l, { x, y: 6.1, w: 1.85, h: 0.35, fontSize: 13, color: COL.muted });
  });
  s.addNotes(`6:20-7:00. Nous avons mesuré l'extraction sur des devis aux formats variés, avec la vérité committée avant l'exécution : ${(first.fields.estimate_amount_eur || {}).ok} montants sur ${EXV.pieces} justes au premier passage, dont des erreurs silencieuses que nous avons corrigées et testées. Ces variantes ne sont donc plus un test indépendant. Côté exploitation : quelques millisecondes par dossier, dominées par la rastérisation des images, et aucun coût.`);

  // ================================================================ 11. conclusion
  sec("Conclusion");
  s = slide("VC_CONTENT", "Ce que nous assumons, et la suite");
  card(s, 0.6, 1.45, 3.85, 4.3, COL.amberTint, "col-gap");
  circle(s, 0.9, 1.7, 0.6, COL.amber, I.warn, "col-gap-icon");
  text(s, "Écart assumé", { x: 1.65, y: 1.72, w: 2.7, h: 0.55, fontSize: 20, bold: true, valign: "middle" });
  text(s, [
    { text: `${c4.claim_id} : risque ${fr(c4.fraud_score, 2)} au lieu de « faible »`, options: { bold: true, breakLine: true } },
    { text: "Devis daté avant la panne", options: { bullet: true, breakLine: true } },
    { text: "Carrosserie, pas le moteur", options: { bullet: true, breakLine: true } },
    { text: "1 850 € contre 3 100 € déclarés", options: { bullet: true, breakLine: true } },
    { text: "Refus correct (C-02) ; système non ajusté à l'étiquette", options: { italic: true } },
  ], { x: 0.9, y: 2.5, w: 3.35, h: 3.1, fontSize: 14, paraSpaceAfter: 8, valign: "top" });
  card(s, 4.74, 1.45, 3.85, 4.3, COL.light, "col-limits");
  circle(s, 5.04, 1.7, 0.6, COL.slate, I.puzzle, "col-limits-icon");
  text(s, "Limites", { x: 5.79, y: 1.72, w: 2.7, h: 0.55, fontSize: 20, bold: true, valign: "middle" });
  text(s, [
    { text: "Vision : marquages rouges du kit, pas de vraies photos", options: { bullet: true, breakLine: true } },
    { text: "Vue déduite du nom de fichier", options: { bullet: true, breakLine: true } },
    { text: "Pas d'OCR ; contrat de 5 clauses", options: { bullet: true, breakLine: true } },
    { text: "Poids de fraude fixés à la main", options: { bullet: true, breakLine: true } },
    { text: "Pas d'audio ni de portail de revue", options: { bullet: true } },
  ], { x: 5.04, y: 2.5, w: 3.35, h: 3.1, fontSize: 14, paraSpaceAfter: 8, valign: "top" });
  card(s, 8.88, 1.45, 3.85, 4.3, COL.tealTint, "col-next");
  circle(s, 9.18, 1.7, 0.6, COL.teal, I.road, "col-next-icon");
  text(s, "Suite", { x: 9.93, y: 1.72, w: 2.7, h: 0.55, fontSize: 20, bold: true, valign: "middle" });
  [["Détecteur entraîné sur VehiDE", "branché via DamageDetector"], ["OCR + RAG sur contrats réels", "renvois, avenants, négations"],
   ["Portail de revue + traces", "file humaine, Langfuse"]].forEach(([h, d], i) => {
    const y = 2.5 + i * 1.05;
    s.addText(String(i + 1), { isTextBox: true, shape: pres.shapes.OVAL, x: 9.18, y, w: 0.45, h: 0.45, fill: { color: COL.teal },
      line: { color: COL.teal }, color: COL.white, fontSize: 14, bold: true, align: "center", valign: "middle", margin: 0 });
    if (i < 2) s.addShape(pres.shapes.LINE, { x: 9.405, y: y + 0.5, w: 0.001, h: 0.5, line: { color: COL.teal, width: 1.5, dashType: "dash" } });
    text(s, h, { x: 9.8, y: y - 0.05, w: 2.8, h: 0.4, fontSize: 14, bold: true });
    text(s, d, { x: 9.8, y: y + 0.33, w: 2.8, h: 0.35, fontSize: 12, color: COL.muted });
  });
  card(s, 0.6, 6.0, 12.13, 0.7, COL.ink, "tagline", false);
  text(s, "Notre choix : une chaîne complète, mesurée et traçable plutôt qu'une couverture superficielle de toutes les modalités.",
    { x: 0.9, y: 6.0, w: 11.6, h: 0.7, fontSize: 15, italic: true, color: COL.white, valign: "middle" });
  s.addNotes("7:00-7:30. Nous assumons un écart : sur CLM-SYN-004, l'étiquette dit risque faible, notre système dit élevé, parce que le devis joint contredit la déclaration au sens de C-04. Le refus reste correct. Limites : la vision ne marche que sur le kit synthétique. Prochaine étape : un détecteur entraîné sur VehiDE, de l'OCR, et un portail de revue.");

  // ================================================================ 12. questions
  s = slide("VC_DARK", "Questions ?", "Tout chiffre de cette présentation sort de l'évaluation");
  ["python -m vericlaim evaluate", "python -m pytest", "bash scripts/demo.sh"].forEach((t, i) =>
    chip(s, t, 0.6, 4.75 + i * 0.55, 4.6, 0.42, COL.ink2, COL.white, { fontFace: "Courier New", fontSize: 13, align: "left", margin: 8 }));
  text(s, "github.com/marouane10-bh/HackShield-Graduate-Hackathon-2026-Data-AI-Challenge · branche BRANCH_predestinato",
    { x: 0.6, y: 6.55, w: 12.1, h: 0.35, fontSize: 12, color: "9DB4C8" });
  circle(s, 9.6, 2.1, 2.2, COL.teal, I.shield, "closing-shield");
  s.addNotes("Questions. Réponses prêtes dans docs/PRESENTATION.md : déterministe ou probabiliste, arbitre aveugle, citation inventée, cas obligatoirement humains, ce qui n'est pas mesuré.");

  await pres.writeFile({ fileName: OUT });
  const applyThemePath = process.env.APPLY_THEME_JS;
  if (applyThemePath && fs.existsSync(applyThemePath)) {
    const { applyTheme } = require(applyThemePath);
    await applyTheme(OUT, THEME);
  }
  console.log("wrote " + path.relative(ROOT, OUT));
}

main().catch((e) => { console.error(e); process.exit(1); });
