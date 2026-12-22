/* =========================================================
   ia.js — Inférence du modèle IA dans le navigateur
   Le modèle (poids) est entraîné en Python : python/ia_modele.py --entrainer
   puis exporté dans model/modele_ia.js (variable MODELE_IA).
   ========================================================= */

/** Construit les 15 variables du modèle (même ordre que en Python) */
function variablesIA(saisies, bilan) {
  const notes = MODULES.map(m => saisies[m.code].note / 100);
  const absences = MODULES.map(m => saisies[m.code].absences / (0.15 * m.heures));
  return [...notes, ...absences, bilan.moyenne / 100, bilan.nbValides / 6, bilan.nbEchecAbs / 6];
}

function libellesIA(saisies, x) {
  return [
    ...MODULES.map(m => `Note ${m.nom} = ${saisies[m.code].note}/100`),
    ...MODULES.map(m => `Absences ${m.nom} = ${saisies[m.code].absences}h (max ${absenceMax(m.heures)}h)`),
    `Moyenne générale = ${Math.round(x[12] * 10000) / 100} %`,
    `Modules validés = ${Math.round(x[13] * 6)}/6`,
    `Modules perdus pour absences = ${Math.round(x[14] * 6)}`,
  ];
}

/** Probabilité de redoublement (0-100) + explication de la prédiction */
function predireRisque(modele, saisies) {
  const bilan = evaluerEtudiant(saisies);
  const x = variablesIA(saisies, bilan);
  const contributions = x.map((xi, i) => modele.poids[i] * (xi - modele.moyenne[i]) / modele.ecart_type[i]);
  const score = contributions.reduce((a, b) => a + b, 0) + modele.biais;
  const proba = 1 / (1 + Math.exp(-score));                 // fonction sigmoïde
  const lib = libellesIA(saisies, x);
  const tri = lib.map((n, i) => [n, contributions[i]]).sort((a, b) => b[1] - a[1]);
  return {
    probabilite: Math.round(proba * 1000) / 10,
    niveau: proba < 0.3 ? "FAIBLE" : proba < 0.7 ? "MODÉRÉ" : "ÉLEVÉ",
    facteursRisque: tri.filter(t => t[1] > 0.05).slice(0, 3),
    facteursProtection: tri.reverse().filter(t => t[1] < -0.05).slice(0, 3),
  };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { variablesIA, predireRisque };
}
