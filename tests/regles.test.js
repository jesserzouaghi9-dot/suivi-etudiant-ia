// Tests JavaScript — lancés par la CI : node --test tests/regles.test.js
const test = require("node:test");
const assert = require("node:assert");
const { MODULES, absenceMax, evaluerModule, evaluerEtudiant } = require("../js/regles.js");

const tous = (note, absences = 0) =>
  Object.fromEntries(MODULES.map(m => [m.code, { note, absences }]));

test("seuil d'absence = 15 % de la charge", () => {
  assert.strictEqual(absenceMax(75), 11.25);
  assert.strictEqual(absenceMax(45), 6.75);
});

test("échec si absences > 15 %", () => {
  assert.strictEqual(evaluerModule(MODULES[0], 90, 12).statut, "ECHEC_ABSENCE");
});

test("paliers de notes", () => {
  const ia = MODULES[1];
  assert.strictEqual(evaluerModule(ia, 60, 0).statut, "VALIDE");
  assert.strictEqual(evaluerModule(ia, 59, 0).statut, "RACHAT");
  assert.strictEqual(evaluerModule(ia, 54, 0).statut, "RATTRAPAGE");
  assert.strictEqual(evaluerModule(ia, 45, 0).statut, "COMPLEMENT_12H");
  assert.strictEqual(evaluerModule(ia, 20, 0).statut, "ACCELERE_20H");
});

test("décisions globales", () => {
  assert.strictEqual(evaluerEtudiant(tous(80)).decision, "ADMIS");
  assert.strictEqual(evaluerEtudiant(tous(30)).decision, "REDOUBLEMENT");
  const s = tous(70); s.JAVA.note = 55; s.OS.note = 45;
  const b = evaluerEtudiant(s);
  assert.strictEqual(b.decision, "REFUS_TECHNIQUE");
  assert.strictEqual(b.nbValides, 4);
});
