// Tests JavaScript du modèle IA et du RAG — node --test tests/ia_rag.test.js
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");

// regles.js, ia.js et rag.js utilisent des variables globales dans le navigateur
const regles = require("../js/regles.js");
Object.assign(global, regles);
const MODELE_IA = require("../model/modele_ia.js");
const { predireRisque } = require("../js/ia.js");
const { decouper, indexer, rechercher, genererLocal, requeteGroq } = require("../js/rag.js");

const EX = {
  Sara:    { CONC:[78,4],  IA:[82,2],  PY:[90,0],  JAVA:[71,6],  SEC:[65,3],  OS:[69,5] },
  Youssef: { CONC:[62,5],  IA:[59,2],  PY:[74,1],  JAVA:[55,8],  SEC:[66,4],  OS:[47,6] },
  Karim:   { CONC:[45,14], IA:[38,8],  PY:[61,2],  JAVA:[52,12], SEC:[57,3],  OS:[30,10] },
};
const saisies = ex => Object.fromEntries(Object.entries(ex).map(([c, [note, absences]]) => [c, { note, absences }]));

test("le JavaScript retrouve les probabilités calculées en Python", () => {
  for (const nom in EX) {
    const p = predireRisque(MODELE_IA, saisies(EX[nom])).probabilite;
    assert.ok(Math.abs(p - MODELE_IA.verification[nom]) < 0.11, `${nom} : ${p} vs ${MODELE_IA.verification[nom]}`);
  }
});

test("niveaux de risque", () => {
  assert.strictEqual(predireRisque(MODELE_IA, saisies(EX.Sara)).niveau, "FAIBLE");
  assert.strictEqual(predireRisque(MODELE_IA, saisies(EX.Karim)).niveau, "ÉLEVÉ");
});

test("RAG : recherche et résumé", () => {
  const texte = fs.readFileSync(path.join(__dirname, "..", "docs", "cours_ia_chapitre1.md"), "utf8");
  const index = indexer(decouper(texte));
  assert.ok(index.passages.length >= 9);
  assert.match(rechercher(index, "Qu'est-ce que le surapprentissage ?", 2)[0].titre, /Surapprentissage/);
  const resume = genererLocal(index, "Résume le cours", rechercher(index, "Résume le cours", 4));
  assert.strictEqual(resume.length, 5);
  assert.deepStrictEqual(rechercher(index, "recette du couscous", 3), []);
});

test("RAG : requête Groq au format OpenAI", () => {
  const texte = fs.readFileSync(path.join(__dirname, "..", "docs", "cours_ia_chapitre1.md"), "utf8");
  const index = indexer(decouper(texte));
  const corps = requeteGroq("openai/gpt-oss-120b", "Résume le cours", rechercher(index, "Résume le cours", 3));
  assert.deepStrictEqual(corps.messages.map(m => m.role), ["system", "user"]);
  assert.strictEqual(corps.reasoning_effort, "low");
  assert.strictEqual(corps.include_reasoning, false);
  assert.strictEqual(requeteGroq("llama-3.3-70b-versatile", "x", []).reasoning_effort, undefined);
});
