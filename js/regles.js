/* =========================================================
   regles.js — Règles métier (identiques à python/evaluation.py)
   Utilisable dans le navigateur ET dans Node (tests CI)
   ========================================================= */

const MODULES = [
  { code: "CONC", nom: "Conception",               heures: 75 },
  { code: "IA",   nom: "Intelligence Artificielle", heures: 45 },
  { code: "PY",   nom: "Programmation Python",      heures: 45 },
  { code: "JAVA", nom: "Programmation Java",        heures: 75 },
  { code: "SEC",  nom: "Sécurité",                  heures: 45 },
  { code: "OS",   nom: "Systèmes d'exploitation",   heures: 60 },
];

const SEUIL_ABSENCE = 0.15;      // 15 % de la charge horaire => échec
const SEUIL_ALERTE_ABSENCE = 0.10; // 10 % => avertissement
const NOTE_VALIDATION = 60;      // note sur 100, validée si >= 60

/** Nombre d'heures d'absence maximum autorisées pour un module */
function absenceMax(heures) {
  return Math.round(heures * SEUIL_ABSENCE * 100) / 100;
}

/** Évalue un module : renvoie statut, action et alertes */
function evaluerModule(module, note, absences) {
  const max = absenceMax(module.heures);
  const taux = absences / module.heures;
  const alertes = [];
  let statut, action;

  if (absences > max) {
    statut = "ECHEC_ABSENCE";
    action = "Échec : absences > 15 % (" + absences + "h / max " + max + "h)";
    alertes.push("[ÉCHEC] " + module.nom + " : seuil d'absence dépassé, module non validé.");
  } else if (note >= NOTE_VALIDATION) {
    statut = "VALIDE";
    action = "Module validé";
  } else if (note >= 58) {
    statut = "RACHAT";
    action = "Rachat (note entre 58 et 60)";
  } else if (note >= 53) {
    statut = "RATTRAPAGE";
    action = "Rattrapage (note entre 53 et 58)";
  } else if (note >= 40) {
    statut = "COMPLEMENT_12H";
    action = "12h de complément de cours (note entre 40 et 53)";
  } else {
    statut = "ACCELERE_20H";
    action = "20h de cours accéléré (note < 40)";
  }

  if (statut !== "ECHEC_ABSENCE" && taux > SEUIL_ALERTE_ABSENCE) {
    alertes.push("[ATTENTION] " + module.nom + " : " + absences + "h d'absence, attention le maximum est " + max + "h.");
  }
  if (statut !== "VALIDE" && statut !== "ECHEC_ABSENCE") {
    alertes.push("[ACTION] " + module.nom + " : " + action + ".");
  }
  return { code: module.code, nom: module.nom, heures: module.heures, note, absences,
           absenceMax: max, statut, valide: statut === "VALIDE", action, alertes };
}

/** Évalue l'étudiant : décision globale + probabilité de redoublement */
function evaluerEtudiant(saisies) {
  // saisies = { CONC: {note, absences}, IA: {...}, ... }
  const resultats = MODULES.map(m =>
    evaluerModule(m, Number(saisies[m.code].note), Number(saisies[m.code].absences)));

  const total = resultats.length;
  const nbValides = resultats.filter(r => r.valide).length;
  const nbEchecAbs = resultats.filter(r => r.statut === "ECHEC_ABSENCE").length;
  const moyenne = Math.round(resultats.reduce((s, r) => s + r.note, 0) / total * 100) / 100;
  const ratio = nbValides / total;

  let decision;
  if (nbValides === total) decision = "ADMIS";
  else if (ratio < 0.5) decision = "REDOUBLEMENT";
  else decision = "REFUS_TECHNIQUE";

  // La probabilité de redoublement est calculée par le modèle IA (js/ia.js)
  const alertes = resultats.flatMap(r => r.alertes);
  if (decision !== "ADMIS" && moyenne >= 58 && moyenne < 60) {
    alertes.unshift("[INFO] Moyenne générale " + moyenne + " % (entre 58 et 60) : rachat global possible.");
  }
  return { resultats, nbValides, total, moyenne, decision, nbEchecAbs, alertes };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { MODULES, absenceMax, evaluerModule, evaluerEtudiant };
}
