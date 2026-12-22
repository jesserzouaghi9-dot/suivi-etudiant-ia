"""
rag.py — Résumé de cours / questions-réponses par RAG (même logique que js/rag.js)

  python python/rag.py docs/cours_ia_chapitre1.md                       # résumé local
  python python/rag.py docs/cours_ia_chapitre1.md -q "Qu'est-ce que le surapprentissage ?"
  python python/rag.py cours.pdf --llm        # génération par Groq (variable GROQ_API_KEY)

Fichiers acceptés : .txt, .md, .pdf (le PDF nécessite : pip install pypdf)
"""
import argparse
import json
import math
import os
import re
import unicodedata
import urllib.error
import urllib.request

MOTS_VIDES = set(("a au aux avec ce ces cet cette dans de des du elle en et est être il ils "
                  "je la le les leur lui ma mais me même mes moi mon ne nos notre nous on ou où par pas pour qu que "
                  "qui sa se ses son sont sur ta te tes toi ton tu un une vos votre vous c d j l m n s t y été sont "
                  "plus comme aussi ainsi donc car si cela ceci tout tous toute toutes très peut fait faire entre "
                  "chaque sans sous leurs dont alors après avant être avoir quand quel quelle quels quelles est-ce comment quoi pourquoi combien explique expliquer").split())
MOTS_VIDES = {unicodedata.normalize("NFD", m).encode("ascii", "ignore").decode() for m in MOTS_VIDES} | MOTS_VIDES
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MODELE_LLM = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")


def tokeniser(texte):
    t = unicodedata.normalize("NFD", texte.lower()).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-z0-9\s-]", " ", t)
    return [m for m in t.split() if len(m) > 2 and m not in MOTS_VIDES]


def phrases(texte):
    texte = re.sub(r"\s+", " ", texte)
    return [p.strip() for p in re.findall(r"[^.!?]+[.!?]+(?:\s|$)|[^.!?]+$", texte) if len(p.strip()) > 25]


def decouper(texte, taille=600):
    passages, titre, courant = [], "", ""
    for p in [p.strip() for p in re.split(r"\n\s*\n", texte) if p.strip()]:
        if re.match(r"^#+\s", p):              # nouveau titre : on ferme le passage en cours
            if courant:
                passages.append({"titre": titre, "texte": courant})
                courant = ""
            titre = re.sub(r"^#+\s*", "", p)
            continue
        if courant and len(courant) + len(p) > taille:
            passages.append({"titre": titre, "texte": courant})
            courant = ""
        courant += (" " if courant else "") + p
    if courant:
        passages.append({"titre": titre, "texte": courant})
    return [{"id": i + 1, **c} for i, c in enumerate(passages)]


class Index:
    """Index TF-IDF des passages."""

    def __init__(self, passages):
        self.passages = passages
        tfs = []
        self.df = {}
        for c in passages:
            tf = {}
            for m in tokeniser(c["titre"] + " " + c["texte"]):
                tf[m] = tf.get(m, 0) + 1
            for m in tf:
                self.df[m] = self.df.get(m, 0) + 1
            tfs.append(tf)
        self.vecteurs = [self.vecteur(tf) for tf in tfs]

    def idf(self, m):
        return math.log((len(self.passages) + 1) / (self.df.get(m, 0) + 1)) + 1

    def vecteur(self, tf):
        return {m: (1 + math.log(n)) * self.idf(m) for m, n in tf.items()}

    def vecteur_texte(self, texte):
        tf = {}
        for m in tokeniser(texte):
            tf[m] = tf.get(m, 0) + 1
        return self.vecteur(tf)

    def centroide(self):
        c = {}
        for v in self.vecteurs:
            for m, x in v.items():
                c[m] = c.get(m, 0) + x / len(self.vecteurs)
        return c


def cosinus(a, b):
    p = sum(x * b.get(m, 0) for m, x in a.items())
    na, nb = math.sqrt(sum(x * x for x in a.values())), math.sqrt(sum(x * x for x in b.values()))
    return p / (na * nb) if na and nb else 0.0


def est_resume(q):
    return not q.strip() or re.search(r"r[ée]sum|synth[eè]se|points? (cl[ée]s|essentiels)|l'essentiel", q, re.I)


def rechercher(index, question, k=4):
    q = index.centroide() if est_resume(question) else index.vecteur_texte(question)
    res = [{**c, "score": cosinus(q, v)} for c, v in zip(index.passages, index.vecteurs)]
    return [c for c in sorted(res, key=lambda c: -c["score"])[:k] if c["score"] > 0]


def generer_local(index, question, trouves, nb_phrases=5):
    resume = est_resume(question)
    q = index.centroide() if resume else index.vecteur_texte(question)
    cand = []
    for c in trouves:
        for pos, p in enumerate(phrases(c["texte"])):
            cand.append({"texte": p, "source": c["id"], "ordre": c["id"] * 100 + pos,
                         "score": cosinus(q, index.vecteur_texte(p)) + c["score"] + (0.05 if pos == 0 else 0)})
    n = nb_phrases if resume else min(3, nb_phrases)
    choix = sorted(sorted(cand, key=lambda p: -p["score"])[:n], key=lambda p: p["ordre"])
    return [f"{p['texte']} [{p['source']}]" for p in choix]


def requete_groq(question, trouves, modele=MODELE_LLM):
    """Corps de la requête « chat completions » (format OpenAI, même contenu que js/rag.js)."""
    contexte = "\n\n".join(f"[{c['id']}] ({c['titre']})\n{c['texte']}" for c in trouves)
    consigne = ("Fais un résumé structuré du cours en 5 à 8 points, en français, pour un étudiant."
                if est_resume(question) else "Réponds en français à la question suivante : " + question)
    corps = {"model": modele, "temperature": 0.2, "max_completion_tokens": 2048,
             "messages": [
                 {"role": "system",
                  "content": "Tu es un assistant pédagogique. Utilise UNIQUEMENT les extraits fournis. "
                             "Cite la source de chaque idée avec son numéro entre crochets, ex. [2]. "
                             "Si l'information n'est pas dans les extraits, dis-le. "
                             "Réponds par une liste de points, sans tableau."},
                 {"role": "user", "content": f"Extraits du cours :\n\n{contexte}\n\n{consigne}"}]}
    if modele.startswith("openai/gpt-oss"):   # modèles à raisonnement : réponse finale seulement
        corps["reasoning_effort"] = "low"
        corps["include_reasoning"] = False
    return corps


def appeler_groq(corps, cle):
    """Envoie la requête à Groq et renvoie (code HTTP, réponse JSON)."""
    url = os.environ.get("GROQ_BASE_URL", GROQ_BASE_URL).rstrip("/") + "/chat/completions"
    req = urllib.request.Request(url, data=json.dumps(corps).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {cle}",
                                          "User-Agent": "suivi-etudiant-ia/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except ValueError:
            return e.code, {"error": {"message": f"erreur HTTP {e.code}"}}


def generer_llm(question, trouves, cle, modele=MODELE_LLM):
    code, data = appeler_groq(requete_groq(question, trouves, modele), cle)
    if code != 200:
        raise RuntimeError(f"Groq ({code}) : {data.get('error', {}).get('message', data)}")
    texte = data["choices"][0]["message"].get("content") or ""
    if not texte.strip():
        raise RuntimeError("Réponse vide du modèle")
    return [l.strip() for l in texte.split("\n") if l.strip()]


def lire_document(chemin):
    if chemin.lower().endswith(".pdf"):
        from pypdf import PdfReader  # pip install pypdf
        return "\n\n".join(page.extract_text() or "" for page in PdfReader(chemin).pages)
    with open(chemin, encoding="utf-8") as f:
        return f.read()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="RAG : résumé ou question sur un cours")
    ap.add_argument("document")
    ap.add_argument("-q", "--question", default="Résume le cours")
    ap.add_argument("-k", type=int, default=4, help="nombre de passages récupérés")
    ap.add_argument("--llm", action="store_true", help="générer avec Groq (variable GROQ_API_KEY)")
    ap.add_argument("--modele", default=MODELE_LLM, help="modèle Groq (défaut : %(default)s)")
    a = ap.parse_args()

    passages = decouper(lire_document(a.document))
    index = Index(passages)
    trouves = rechercher(index, a.question, a.k)
    print(f"Document découpé en {len(passages)} passages — question : « {a.question} »\n")
    print("Passages récupérés (Retrieval) :")
    for c in trouves:
        print(f"  [{c['id']}] score {c['score']:.3f}  {c['titre']}")
    cle = os.environ.get("GROQ_API_KEY")
    if a.llm and cle:
        print(f"\nGénération par le modèle de langage (Groq, {a.modele}) :")
        lignes = generer_llm(a.question, trouves, cle, a.modele)
    else:
        if a.llm:
            print("\n(GROQ_API_KEY absente : génération locale)")
        print("\nRésumé extractif local (Generation) :")
        lignes = generer_local(index, a.question, trouves)
    for l in lignes:
        print("  -", l)
