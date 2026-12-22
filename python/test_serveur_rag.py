"""Tests du mode LLM (Groq) sans Internet : un faux serveur Groq remplace l'API réelle."""
import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import rag
import serveur_rag

RECU = {}


class FauxGroq(BaseHTTPRequestHandler):
    """Imite POST /openai/v1/chat/completions de Groq."""
    def do_POST(self):
        RECU["auth"] = self.headers.get("Authorization")
        RECU["corps"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if RECU["auth"] != "Bearer gsk_test":
            code, rep = 401, {"error": {"message": "Invalid API Key"}}
        else:
            code, rep = 200, {"choices": [{"message": {"role": "assistant",
                                                        "content": "- Le RAG cite ses sources [8]\n- Point 2 [1]"}}]}
        data = json.dumps(rep).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


def demarrer(serveur):
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    return serveur


class TestGroq(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.faux = demarrer(ThreadingHTTPServer(("127.0.0.1", 0), FauxGroq))
        os.environ["GROQ_BASE_URL"] = f"http://127.0.0.1:{cls.faux.server_port}/openai/v1"
        os.environ["GROQ_API_KEY"] = "gsk_test"
        cls.relais = demarrer(serveur_rag.creer_serveur(port=0))
        cls.url = f"http://127.0.0.1:{cls.relais.server_port}"
        cours = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(rag.__file__))), "docs", "cours_ia_chapitre1.md")
        index = rag.Index(rag.decouper(rag.lire_document(cours)))
        cls.trouves = rag.rechercher(index, "Résume le cours", 3)

    @classmethod
    def tearDownClass(cls):
        cls.faux.shutdown(); cls.relais.shutdown()
        for v in ("GROQ_BASE_URL", "GROQ_API_KEY"):
            os.environ.pop(v, None)

    def post(self, chemin, corps):
        req = urllib.request.Request(self.url + chemin, data=json.dumps(corps).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_requete_format_openai(self):
        c = rag.requete_groq("Résume le cours", self.trouves, "openai/gpt-oss-120b")
        self.assertEqual([m["role"] for m in c["messages"]], ["system", "user"])
        self.assertIn("[", c["messages"][1]["content"])
        self.assertEqual(c["reasoning_effort"], "low")
        self.assertNotIn("reasoning_effort", rag.requete_groq("x", self.trouves, "llama-3.3-70b-versatile"))

    def test_appel_direct(self):
        lignes = rag.generer_llm("Résume le cours", self.trouves, "gsk_test", "openai/gpt-oss-120b")
        self.assertEqual(lignes[0], "- Le RAG cite ses sources [8]")
        self.assertEqual(RECU["auth"], "Bearer gsk_test")

    def test_mauvaise_cle(self):
        with self.assertRaises(RuntimeError) as ctx:
            rag.generer_llm("Résume le cours", self.trouves, "gsk_fausse")
        self.assertIn("401", str(ctx.exception))

    def test_relais_ajoute_la_cle(self):
        code, data = self.post("/api/groq", rag.requete_groq("Résume le cours", self.trouves))
        self.assertEqual(code, 200)
        self.assertEqual(RECU["auth"], "Bearer gsk_test")        # ajoutée par le serveur
        self.assertIn("sources [8]", data["choices"][0]["message"]["content"])

    def test_relais_filtre_les_champs(self):
        corps = rag.requete_groq("x", self.trouves); corps["tools"] = [{"type": "function"}]
        self.post("/api/groq", corps)
        self.assertNotIn("tools", RECU["corps"])

    def test_relais_sante_et_fichiers_caches(self):
        with urllib.request.urlopen(self.url + "/api/sante") as r:
            self.assertTrue(json.load(r)["cle_configuree"])
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(self.url + "/.gitignore")
        self.assertEqual(ctx.exception.code, 403)
        with urllib.request.urlopen(self.url + "/index.html") as r:
            self.assertIn(b"Suivi", r.read())


if __name__ == "__main__":
    unittest.main()
