"""
e2e_recette.py — Validation fonctionnelle automatisée (tests de bout en bout)
Ouvre le site dans un vrai navigateur (Chromium), joue la fiche de recette et compare
les résultats affichés avec les résultats attendus.

  pip install playwright && playwright install chromium
  python tests/e2e_recette.py                                   # site local (index.html)
  SITE_URL=https://<compte>.github.io/suivi-etudiant-ia/ python tests/e2e_recette.py   # site déployé
"""
import os
import pathlib
import sys

from playwright.sync_api import sync_playwright

RACINE = pathlib.Path(__file__).resolve().parent.parent
URL = os.environ.get("SITE_URL") or (RACINE / "index.html").as_uri()

ATTENDUS = {
    "admis": {"decision": "Sara — ADMIS", "moyenne": "75.83 %", "valides": "6 / 6", "niveau": "Risque FAIBLE",
              "statuts": ["Validé"] * 6},
    "refus": {"decision": "Youssef — REFUS TECHNIQUE", "moyenne": "60.5 %", "valides": "3 / 6",
              "niveau": "Risque MODÉRÉ",
              "statuts": ["Validé", "Rachat", "Validé", "Rattrapage", "Validé", "Complément 12h"]},
    "redoublant": {"decision": "Karim — REDOUBLEMENT", "moyenne": "47.17 %", "valides": "1 / 6",
                   "niveau": "Risque ÉLEVÉ",
                   "statuts": ["Échec absences", "Échec absences", "Validé", "Échec absences",
                               "Rattrapage", "Échec absences"]},
}

resultats = []


def verifier(cas, controle, attendu, obtenu):
    ok = attendu == obtenu
    resultats.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} | {cas:<16} | {controle:<22} | attendu : {attendu} | obtenu : {obtenu}")


def saisir(page, notes, absences):
    for code, n, a in zip(["CONC", "IA", "PY", "JAVA", "SEC", "OS"], notes, absences):
        page.fill(f"#note-{code}", str(n))
        page.fill(f"#abs-{code}", str(a))
    page.click("button[type=submit]")


with sync_playwright() as p:
    navigateur = p.chromium.launch()
    page = navigateur.new_page()
    erreurs_console = []
    page.on("console", lambda m: erreurs_console.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: erreurs_console.append(str(e)))
    page.goto(URL)
    version = page.inner_text("#version")
    print(f"Recette de : {URL}\nVersion affichée : {version}\n")
    if os.environ.get("COMMIT_ATTENDU"):        # le site en ligne est-il bien le dernier commit ?
        verifier("version", "commit déployé", os.environ["COMMIT_ATTENDU"][:7], version.split()[1])

    # R1 à R3 : jeu d'essai
    for cas, att in ATTENDUS.items():
        page.click(f"[data-exemple={cas}]")
        page.click("button[type=submit]")
        verifier(cas, "décision", att["decision"], page.inner_text("#decision h3"))
        verifier(cas, "moyenne", att["moyenne"], page.inner_text("#moyenne"))
        verifier(cas, "modules validés", att["valides"], page.inner_text("#valides"))
        verifier(cas, "statuts des modules", att["statuts"],
                 page.locator("#tableau-resultats tbody .badge").all_inner_texts())
        verifier(cas, "niveau de risque IA", att["niveau"], page.inner_text("#niveau-ia"))

    # R4 à R6 : cas limites des absences (Java : 75 h -> max 11,25 h)
    saisir(page, [70] * 6, [0, 0, 0, 11.25, 0, 0])
    verifier("limite 11,25 h", "statut Java", "Validé", page.locator("#tableau-resultats tbody .badge").nth(3).inner_text())
    saisir(page, [70] * 6, [0, 0, 0, 11.5, 0, 0])
    verifier("limite 11,5 h", "statut Java", "Échec absences", page.locator("#tableau-resultats tbody .badge").nth(3).inner_text())
    saisir(page, [70, 59.5, 58, 57.5, 53, 52.5], [0] * 6)
    verifier("paliers de notes", "statuts", ["Validé", "Rachat", "Rachat", "Rattrapage", "Rattrapage", "Complément 12h"],
             page.locator("#tableau-resultats tbody .badge").all_inner_texts())

    # R7 : saisie invalide
    page.fill("#note-IA", "120")
    page.evaluate("document.getElementById('form-etudiant').noValidate = true")
    page.click("button[type=submit]")
    verifier("saisie invalide", "message d'erreur", "Note invalide pour Intelligence Artificielle", page.inner_text("#erreur"))

    # R8 et R9 : assistant RAG
    page.click("#btn-exemple-cours")
    page.click("#btn-resumer")
    verifier("RAG résumé", "nombre de points", 5, page.locator("#reponse-rag li").count())
    page.fill("#question", "Qu'est-ce que le surapprentissage ?")
    page.click("#btn-question")
    verifier("RAG question", "1er passage trouvé", True,
             "Surapprentissage" in page.locator("#passages-rag li b").first.inner_text())

    # R12 : mode Groq sans clé (et sans serveur relais) -> message clair, pas de plantage
    if URL.startswith("file:") or "github.io" in URL:
        page.check("input[name=mode][value=llm]")
        page.fill("#cle-api", "")
        page.click("#btn-resumer")
        verifier("RAG Groq sans clé", "message d'erreur", True, "clé Groq" in page.inner_text("#erreur-rag"))
        page.check("input[name=mode][value=local]")

    verifier("console", "erreurs JavaScript", [], erreurs_console)
    navigateur.close()

print(f"\n{sum(resultats)}/{len(resultats)} contrôles conformes")
sys.exit(0 if all(resultats) else 1)
