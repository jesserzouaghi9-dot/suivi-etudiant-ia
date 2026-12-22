"""
serveur_rag.py — Serveur local : site web + relais sécurisé vers l'API Groq
===========================================================================
La clé Groq reste sur le serveur (variable d'environnement) : elle n'est jamais
envoyée au navigateur ni écrite dans le code. C'est l'architecture recommandée.

  Linux / macOS :  export GROQ_API_KEY=gsk_...
  PowerShell    :  $env:GROQ_API_KEY="gsk_..."
  puis          :  python python/serveur_rag.py        ->  http://localhost:8000

Routes :
  GET  /               le site (index.html, css, js, model, docs)
  GET  /api/sante      indique si le relais est actif et si une clé est configurée
  POST /api/groq       transmet la requête « chat completions » à Groq en ajoutant la clé
"""
import argparse
import json
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rag import MODELE_LLM, appeler_groq  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAMPS_AUTORISES = {"model", "messages", "temperature", "max_completion_tokens",
                    "reasoning_effort", "include_reasoning"}
TAILLE_MAX = 200_000  # octets


class Gestionnaire(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=RACINE, **kwargs)

    def repondre_json(self, code, donnees):
        corps = json.dumps(donnees, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self):
        chemin = self.path.split("?")[0]
        if chemin == "/api/sante":
            return self.repondre_json(200, {"relais": True, "cle_configuree": bool(os.environ.get("GROQ_API_KEY")),
                                            "modele_defaut": MODELE_LLM})
        # sécurité : ne jamais servir les fichiers cachés (.env, .git, …) ni sortir du dossier
        if "/." in chemin or ".." in chemin:
            return self.repondre_json(403, {"error": {"message": "accès interdit"}})
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/groq":
            return self.repondre_json(404, {"error": {"message": "route inconnue"}})
        cle = os.environ.get("GROQ_API_KEY")
        if not cle:
            return self.repondre_json(500, {"error": {"message": "GROQ_API_KEY n'est pas définie sur le serveur"}})
        taille = int(self.headers.get("Content-Length", 0))
        if taille <= 0 or taille > TAILLE_MAX:
            return self.repondre_json(413, {"error": {"message": "requête vide ou trop grande"}})
        try:
            corps = json.loads(self.rfile.read(taille))
        except ValueError:
            return self.repondre_json(400, {"error": {"message": "JSON invalide"}})
        # on ne transmet que les champs prévus (pas d'outils, pas de streaming…)
        corps = {k: v for k, v in corps.items() if k in CHAMPS_AUTORISES}
        if not isinstance(corps.get("messages"), list):
            return self.repondre_json(400, {"error": {"message": "champ messages manquant"}})
        corps.setdefault("model", MODELE_LLM)
        try:
            code, data = appeler_groq(corps, cle)
        except OSError as e:
            return self.repondre_json(502, {"error": {"message": f"Groq injoignable : {e}"}})
        return self.repondre_json(code, data)

    def log_message(self, fmt, *args):  # journal court, sans en-têtes (donc sans clé)
        sys.stderr.write(f"[serveur] {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}\n")


def creer_serveur(port=8000, hote="127.0.0.1"):
    return ThreadingHTTPServer((hote, port), Gestionnaire)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Site + relais Groq")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    serveur = creer_serveur(a.port)   # 127.0.0.1 : accessible uniquement depuis ce PC
    etat = "configurée" if os.environ.get("GROQ_API_KEY") else "ABSENTE (définissez GROQ_API_KEY)"
    print(f"Site      : http://localhost:{a.port}")
    print(f"Relais    : POST http://localhost:{a.port}/api/groq  ->  {os.environ.get('GROQ_BASE_URL', 'https://api.groq.com/openai/v1')}")
    print(f"Clé Groq  : {etat}   |   modèle par défaut : {MODELE_LLM}")
    print("Ctrl + C pour arrêter")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nServeur arrêté")
