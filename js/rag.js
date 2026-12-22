/* =========================================================
   rag.js — RAG (Retrieval-Augmented Generation) dans le navigateur
   1. Découpage du document en passages (chunks)
   2. Indexation TF-IDF
   3. Recherche des passages les plus proches (similarité cosinus)
   4. Génération : résumé extractif local OU modèle de langage (API Groq)
   ========================================================= */

const MOTS_VIDES = new Set(("a au aux avec ce ces cet cette dans de des du elle en et est être il ils " +
  "je la le les leur lui ma mais me même mes moi mon ne nos notre nous on ou où par pas pour qu que " +
  "qui sa se ses son sont sur ta te tes toi ton tu un une vos votre vous c d j l m n s t y été sont " +
  "plus comme aussi ainsi donc car si cela ceci tout tous toute toutes très peut fait faire entre " +
  "chaque sans sous leurs dont alors après avant être avoir quand quel quelle quels quelles est-ce comment quoi pourquoi combien explique expliquer").split(" "));

/** Minuscules, sans accents, sans mots vides */
function tokeniser(texte) {
  return texte.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9\s-]/g, " ").split(/\s+/)
    .filter(m => m.length > 2 && !MOTS_VIDES.has(m));
}

/** Découpe un texte en phrases */
function phrases(texte) {
  return texte.replace(/\s+/g, " ").match(/[^.!?]+[.!?]+(\s|$)|[^.!?]+$/g)?.map(p => p.trim()).filter(p => p.length > 25) || [];
}

/** Découpe le document en passages d'environ `taille` caractères (par paragraphes) */
function decouper(texte, taille = 600) {
  const paragraphes = texte.split(/\n\s*\n/).map(p => p.trim()).filter(Boolean);
  const passages = [];
  let titre = "", courant = "";
  for (const p of paragraphes) {
    if (/^#+\s/.test(p)) {                       // nouveau titre : on ferme le passage en cours
      if (courant) { passages.push({ titre, texte: courant }); courant = ""; }
      titre = p.replace(/^#+\s*/, ""); continue;
    }
    if (courant && (courant.length + p.length) > taille) { passages.push({ titre, texte: courant }); courant = ""; }
    courant += (courant ? " " : "") + p;
  }
  if (courant) passages.push({ titre, texte: courant });
  return passages.map((c, i) => ({ id: i + 1, ...c }));
}

/** Construit l'index TF-IDF des passages */
function indexer(passages) {
  const N = passages.length, df = {};
  const tfs = passages.map(c => {
    const tf = {};
    tokeniser(c.titre + " " + c.texte).forEach(m => tf[m] = (tf[m] || 0) + 1);
    Object.keys(tf).forEach(m => df[m] = (df[m] || 0) + 1);
    return tf;
  });
  const idf = m => Math.log((N + 1) / ((df[m] || 0) + 1)) + 1;
  const vecteur = tf => { const v = {}; for (const m in tf) v[m] = (1 + Math.log(tf[m])) * idf(m); return v; };
  return { passages, idf, vecteur, vecteurs: tfs.map(vecteur) };
}

function cosinus(a, b) {
  let p = 0, na = 0, nb = 0;
  for (const m in a) { na += a[m] * a[m]; if (b[m]) p += a[m] * b[m]; }
  for (const m in b) nb += b[m] * b[m];
  return na && nb ? p / Math.sqrt(na * nb) : 0;
}

function vecteurTexte(index, texte) {
  const tf = {}; tokeniser(texte).forEach(m => tf[m] = (tf[m] || 0) + 1);
  return index.vecteur(tf);
}

/** Centre de gravité du document : sert pour le résumé global */
function centroide(index) {
  const c = {};
  index.vecteurs.forEach(v => { for (const m in v) c[m] = (c[m] || 0) + v[m] / index.vecteurs.length; });
  return c;
}

const EST_RESUME = q => !q.trim() || /r[ée]sum|synth[eè]se|points? (cl[ée]s|essentiels)|l'essentiel/i.test(q);

/** RECHERCHE : les k passages les plus pertinents */
function rechercher(index, question, k = 4) {
  const q = EST_RESUME(question) ? centroide(index) : vecteurTexte(index, question);
  return index.passages.map((c, i) => ({ ...c, score: cosinus(q, index.vecteurs[i]) }))
    .sort((a, b) => b.score - a.score).slice(0, k).filter(c => c.score > 0);
}

/** GÉNÉRATION LOCALE : résumé extractif (les phrases les plus représentatives) */
function genererLocal(index, question, passagesTrouves, nbPhrases = 5) {
  const resume = EST_RESUME(question);
  const q = resume ? centroide(index) : vecteurTexte(index, question);
  const candidates = [];
  passagesTrouves.forEach(c => phrases(c.texte).forEach((p, pos) =>
    candidates.push({ texte: p, source: c.id, ordre: c.id * 100 + pos,
                      score: cosinus(q, vecteurTexte(index, p)) + c.score + (pos === 0 ? 0.05 : 0) })));
  const n = resume ? nbPhrases : Math.min(3, nbPhrases);
  const choix = candidates.sort((a, b) => b.score - a.score).slice(0, n).sort((a, b) => a.ordre - b.ordre);
  return choix.map(p => `${p.texte} [${p.source}]`);
}

/* ---------- GÉNÉRATION PAR LLM : API Groq (compatible OpenAI) ---------- */
const GROQ_URL = "https://api.groq.com/openai/v1/chat/completions";
const MODELE_GROQ = "openai/gpt-oss-120b";

/** Corps de la requête « chat completions » envoyée à Groq */
function requeteGroq(modele, question, passagesTrouves) {
  const contexte = passagesTrouves.map(c => `[${c.id}] (${c.titre})\n${c.texte}`).join("\n\n");
  const consigne = EST_RESUME(question)
    ? "Fais un résumé structuré du cours en 5 à 8 points, en français, pour un étudiant."
    : "Réponds en français à la question suivante : " + question;
  const corps = {
    model: modele || MODELE_GROQ,
    temperature: 0.2,
    max_completion_tokens: 2048,
    messages: [
      { role: "system", content: "Tu es un assistant pédagogique. Utilise UNIQUEMENT les extraits fournis. " +
        "Cite la source de chaque idée avec son numéro entre crochets, ex. [2]. " +
        "Si l'information n'est pas dans les extraits, dis-le. Réponds par une liste de points, sans tableau." },
      { role: "user", content: `Extraits du cours :\n\n${contexte}\n\n${consigne}` },
    ],
  };
  if (corps.model.startsWith("openai/gpt-oss")) {   // modèles à raisonnement : réponse finale seulement
    corps.reasoning_effort = "low";
    corps.include_reasoning = false;
  }
  return corps;
}

/** Appelle Groq directement (clé saisie) ou via le serveur relais local (url = "/api/groq") */
async function genererLLM({ cle, modele, question, passages, url = GROQ_URL }) {
  const entetes = { "Content-Type": "application/json" };
  if (cle) entetes.Authorization = "Bearer " + cle;
  let reponse;
  try {
    reponse = await fetch(url, { method: "POST", headers: entetes,
                                  body: JSON.stringify(requeteGroq(modele, question, passages)) });
  } catch (e) {   // réseau coupé ou appel bloqué par le navigateur (CORS)
    throw new Error("Appel à Groq impossible depuis le navigateur (réseau ou CORS). " +
      "Lancez le serveur relais : python python/serveur_rag.py puis ouvrez http://localhost:8000");
  }
  const data = await reponse.json().catch(() => ({}));
  if (!reponse.ok) {
    const msg = data.error?.message || ("erreur HTTP " + reponse.status);
    if (reponse.status === 401) throw new Error("Clé Groq refusée (401) : vérifiez la clé gsk_… — " + msg);
    if (reponse.status === 429) throw new Error("Limite de requêtes Groq atteinte (429) : patientez une minute — " + msg);
    throw new Error("Groq : " + msg);
  }
  const texte = data.choices?.[0]?.message?.content || "";
  if (!texte.trim()) throw new Error("Réponse vide du modèle : réessayez ou choisissez un autre modèle.");
  return texte.split("\n").map(l => l.trim()).filter(Boolean);
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { tokeniser, phrases, decouper, indexer, rechercher, genererLocal, EST_RESUME, requeteGroq, genererLLM };
}
