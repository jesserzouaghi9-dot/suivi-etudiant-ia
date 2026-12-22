/* =========================================================
   app.js — Manipulation du DOM : saisie, résultats, analyse IA, RAG
   ========================================================= */

const EXEMPLES = {
  admis:      { CONC:[78,4],  IA:[82,2],  PY:[90,0],  JAVA:[71,6],  SEC:[65,3],  OS:[69,5] },
  refus:      { CONC:[62,5],  IA:[59,2],  PY:[74,1],  JAVA:[55,8],  SEC:[66,4],  OS:[47,6] },
  redoublant: { CONC:[45,14], IA:[38,8],  PY:[61,2],  JAVA:[52,12], SEC:[57,3],  OS:[30,10] },
};

const LIBELLES = {
  VALIDE: "Validé", RACHAT: "Rachat", RATTRAPAGE: "Rattrapage",
  COMPLEMENT_12H: "Complément 12h", ACCELERE_20H: "Accéléré 20h", ECHEC_ABSENCE: "Échec absences",
  ADMIS: "ADMIS", REFUS_TECHNIQUE: "REFUS TECHNIQUE", REDOUBLEMENT: "REDOUBLEMENT",
};

const $ = id => document.getElementById(id);

/* ---------------- 1. Formulaire ---------------- */
function construireFormulaire() {
  const tbody = document.querySelector("#saisie tbody");
  MODULES.forEach(m => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${m.nom}</td>
      <td class="num">${m.heures} h</td>
      <td class="num">${absenceMax(m.heures)} h</td>
      <td><input type="number" min="0" max="100" step="0.5" id="note-${m.code}" required></td>
      <td><input type="number" min="0" max="${m.heures}" step="0.25" id="abs-${m.code}" value="0" required></td>`;
    tbody.appendChild(tr);
  });
}

function lireSaisies() {
  const saisies = {};
  for (const m of MODULES) {
    const note = parseFloat($("note-" + m.code).value);
    const absences = parseFloat($("abs-" + m.code).value);
    if (isNaN(note) || note < 0 || note > 100) throw new Error("Note invalide pour " + m.nom);
    if (isNaN(absences) || absences < 0) throw new Error("Absences invalides pour " + m.nom);
    saisies[m.code] = { note, absences };
  }
  return saisies;
}

function remplirExemple(nom) {
  const ex = EXEMPLES[nom];
  for (const code in ex) {
    $("note-" + code).value = ex[code][0];
    $("abs-" + code).value = ex[code][1];
  }
  $("nom").value = { admis: "Sara", refus: "Youssef", redoublant: "Karim" }[nom];
}

/* ---------------- 2. Résultats + analyse IA ---------------- */
function ajouterItems(ul, items, vide) {
  ul.innerHTML = "";
  (items.length ? items : [[vide, 0]]).forEach(([texte, c]) => {
    const li = document.createElement("li");
    li.textContent = texte;
    if (c) {
      const s = document.createElement("span");
      s.className = "contrib";
      s.textContent = (c > 0 ? "+" : "") + c.toFixed(2);
      li.appendChild(s);
    }
    ul.appendChild(li);
  });
}

function afficher(bilan, ia, nomEtudiant) {
  $("resultats").hidden = false;

  const tbody = document.querySelector("#tableau-resultats tbody");
  tbody.innerHTML = "";
  bilan.resultats.forEach(r => {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${r.nom}</td><td class="num">${r.note}</td>
      <td class="num">${r.absences} / ${r.absenceMax} h</td>
      <td><span class="badge ${r.statut.toLowerCase()}">${LIBELLES[r.statut]}</span></td>
      <td>${r.action}</td>`;
    tbody.appendChild(tr);
  });

  const carte = $("decision");
  carte.className = "decision " + bilan.decision.toLowerCase();
  carte.querySelector("h3").textContent = (nomEtudiant || "Étudiant") + " — " + LIBELLES[bilan.decision];
  $("moyenne").textContent = bilan.moyenne + " %";
  $("valides").textContent = bilan.nbValides + " / " + bilan.total;
  $("proba").textContent = ia.probabilite + " %";
  $("jauge").style.width = ia.probabilite + "%";

  // Panneau IA
  const niv = $("niveau-ia");
  niv.textContent = "Risque " + ia.niveau;
  niv.className = "niveau " + ia.niveau.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  ajouterItems($("facteurs-risque"), ia.facteursRisque, "Aucun facteur de risque marqué");
  ajouterItems($("facteurs-protection"), ia.facteursProtection, "Aucun facteur protecteur marqué");
  const m = MODELE_IA.metriques;
  $("info-modele").textContent = `Modèle : régression logistique entraînée sur ${m.n_entrainement} étudiants ` +
    `(test sur ${m.n_test}) — exactitude ${(m.exactitude * 100).toFixed(1)} %, AUC ${m.auc}. ` +
    `La prédiction est une aide : la décision finale revient au conseil de classe.`;

  // Alertes (règles + IA)
  const alertes = [...bilan.alertes];
  if (ia.niveau === "ÉLEVÉ" && bilan.decision !== "REDOUBLEMENT")
    alertes.unshift(`[IA] Risque élevé de redoublement (${ia.probabilite} %) : rendez-vous conseillé avec le tuteur.`);
  else if (ia.niveau === "MODÉRÉ")
    alertes.unshift(`[IA] Risque modéré (${ia.probabilite} %) : suivez le plan de rattrapage proposé.`);
  if (alertes.length === 0) alertes.push("[OK] Aucune alerte : félicitations !");

  const ul = $("alertes");
  ul.innerHTML = "";
  alertes.forEach(a => {
    const li = document.createElement("li");
    const m = a.match(/^\[([^\]]+)\]\s*(.*)$/);   // ex. "[ATTENTION] texte"
    const tag = document.createElement("span");
    tag.className = "tag " + (m ? m[1].normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase() : "info");
    tag.textContent = m ? m[1] : "INFO";
    li.appendChild(tag);
    li.appendChild(document.createTextNode(" " + (m ? m[2] : a)));
    ul.appendChild(li);
  });
  $("resultats").scrollIntoView({ behavior: "smooth" });
}

/* ---------------- 3. RAG ---------------- */
let indexRAG = null;

/** Le site est-il servi par python/serveur_rag.py avec une clé configurée ? */
async function relaisDisponible() {
  if (!location.protocol.startsWith("http")) return false;
  try {
    const r = await fetch("api/sante");
    return r.ok && (await r.json()).cle_configuree === true;
  } catch { return false; }
}

function chargerTexte(texte, source) {
  $("texte-cours").value = texte;
  indexerCours(source);
}

function indexerCours(source) {
  const texte = $("texte-cours").value.trim();
  if (!texte) { indexRAG = null; $("info-doc").textContent = ""; return; }
  indexRAG = indexer(decouper(texte));
  $("info-doc").textContent = `${source || "Texte collé"} : ${texte.length} caractères, ` +
    `${indexRAG.passages.length} passages indexés (TF-IDF).`;
}

async function lirePDF(fichier) {
  if (!window.pdfjsLib) {   // chargement de pdf.js à la demande
    await new Promise((ok, ko) => {
      const s = document.createElement("script");
      s.src = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js";
      s.onload = ok; s.onerror = () => ko(new Error("Impossible de charger pdf.js (connexion Internet ?)"));
      document.head.appendChild(s);
    });
    pdfjsLib.GlobalWorkerOptions.workerSrc = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
  }
  const pdf = await pdfjsLib.getDocument({ data: await fichier.arrayBuffer() }).promise;
  const pages = [];
  for (let i = 1; i <= pdf.numPages; i++) {
    const contenu = await (await pdf.getPage(i)).getTextContent();
    pages.push(contenu.items.map(it => it.str).join(" "));
  }
  return pages.join("\n\n");
}

async function lancerRAG(question) {
  const err = $("erreur-rag");
  err.textContent = "";
  if (!indexRAG) indexerCours();
  if (!indexRAG) { err.textContent = "Chargez ou collez d'abord un cours."; return; }

  const k = parseInt($("k").value, 10) || 4;
  const trouves = rechercher(indexRAG, question, k);
  if (trouves.length === 0) { err.textContent = "Aucun passage du cours ne correspond à cette question."; return; }

  const mode = document.querySelector("input[name=mode]:checked").value;
  let lignes;
  $("titre-sortie").textContent = "Génération en cours…";
  $("sortie-rag").hidden = false;
  try {
    if (mode === "llm") {
      const cle = $("cle-api").value.trim();
      const modele = $("modele-llm").value.trim();
      if (cle) {                                   // 1) appel direct avec la clé saisie
        if (!cle.startsWith("gsk_")) throw new Error("Une clé Groq commence par gsk_ : vérifiez la clé copiée.");
        lignes = await genererLLM({ cle, modele, question, passages: trouves });
      } else if (await relaisDisponible()) {       // 2) serveur relais local : la clé reste sur le serveur
        lignes = await genererLLM({ modele, question, passages: trouves, url: "/api/groq" });
      } else {
        throw new Error("Saisissez votre clé Groq (gsk_…) ou lancez le serveur relais : python python/serveur_rag.py");
      }
    } else {
      lignes = genererLocal(indexRAG, question, trouves);
    }
  } catch (e) {
    err.textContent = e.message;
    $("sortie-rag").hidden = true;
    return;
  }

  $("titre-sortie").textContent = (EST_RESUME(question) ? "Résumé du cours" : "Réponse : " + question) +
    (mode === "llm" ? ` (Groq · ${$("modele-llm").value.trim()})` : " (génération locale)");
  const ul = $("reponse-rag");
  ul.innerHTML = "";
  lignes.forEach(l => { const li = document.createElement("li"); li.textContent = l.replace(/^[-*•]\s*/, ""); ul.appendChild(li); });

  const ol = $("passages-rag");
  ol.innerHTML = "";
  trouves.forEach(c => {
    const li = document.createElement("li");
    li.innerHTML = `<b>[${c.id}] ${c.titre || "Passage"}</b> <span class="score">score ${c.score.toFixed(3)}</span>`;
    const p = document.createElement("p");
    p.textContent = c.texte.length > 260 ? c.texte.slice(0, 260) + "…" : c.texte;
    li.appendChild(p);
    ol.appendChild(li);
  });
}

/* ---------------- Démarrage ---------------- */
document.addEventListener("DOMContentLoaded", () => {
  construireFormulaire();
  if (window.VERSION_SITE) $("version").textContent =
    `version ${VERSION_SITE.commit} du ${VERSION_SITE.date}`;

  document.querySelectorAll("[data-exemple]").forEach(btn =>
    btn.addEventListener("click", () => remplirExemple(btn.dataset.exemple)));

  $("form-etudiant").addEventListener("submit", e => {
    e.preventDefault();
    $("erreur").textContent = "";
    try {
      const saisies = lireSaisies();
      afficher(evaluerEtudiant(saisies), predireRisque(MODELE_IA, saisies), $("nom").value.trim());
    } catch (err) {
      $("erreur").textContent = err.message;
    }
  });

  // RAG
  $("btn-exemple-cours").addEventListener("click", () => chargerTexte(COURS_EXEMPLE, "Cours d'exemple"));
  $("texte-cours").addEventListener("change", () => indexerCours());
  $("fichier").addEventListener("change", async e => {
    const f = e.target.files[0];
    if (!f) return;
    try {
      chargerTexte(f.name.toLowerCase().endsWith(".pdf") ? await lirePDF(f) : await f.text(), f.name);
    } catch (err) { $("erreur-rag").textContent = err.message; }
  });
  document.querySelectorAll("input[name=mode]").forEach(r =>
    r.addEventListener("change", () => $("zone-cle").hidden = r.value !== "llm" || !r.checked));
  $("btn-resumer").addEventListener("click", () => lancerRAG("Résume le cours"));
  $("btn-question").addEventListener("click", () => lancerRAG($("question").value));
});
