# Suivi Étudiant IA

Application web (HTML / CSS / JavaScript DOM) + Python qui :

1. calcule la validation des modules à partir des **notes** et des **heures d'absence** (règles officielles) ;
2. estime le **risque de redoublement** avec un **modèle IA** (régression logistique entraînée sur un historique) et explique sa prédiction ;
3. propose un **assistant RAG** qui résume un cours ou répond à une question en citant ses sources.

## Modules et charges horaires

| Module | Charge | Absence max (15 %) |
|---|---|---|
| Conception | 75 h | 11,25 h |
| Intelligence Artificielle | 45 h | 6,75 h |
| Programmation Python | 45 h | 6,75 h |
| Programmation Java | 75 h | 11,25 h |
| Sécurité | 45 h | 6,75 h |
| Systèmes d'exploitation | 60 h | 9 h |

## Règles
- Absences > 15 % de la charge → **échec du module**
- Note ≥ 60 → **validé** ; 58–60 → **rachat** ; 53–58 → **rattrapage** ;
  40–53 → **12 h de complément** ; < 40 → **20 h de cours accéléré**
- Tous les modules validés → **Admis** ; moins de 50 % validés → **Redoublement** ;
  sinon → **Refus technique**
- Risque de redoublement : **modèle IA** (`python/ia_modele.py`, `js/ia.js`)

## Lancer
```bash
pip install -r requirements.txt
python python/ia_modele.py --entrainer        # entraîne et exporte le modèle IA
python python/evaluation.py                   # démonstration des règles
python python/rag.py docs/cours_ia_chapitre1.md                     # résumé RAG
python python/rag.py docs/cours_ia_chapitre1.md -q "Qu'est-ce que le surapprentissage ?"
python -m unittest discover -s python -v      # tests Python
node --test tests/regles.test.js tests/ia_rag.test.js   # tests JavaScript
playwright install chromium && python tests/e2e_recette.py   # recette dans un navigateur
```
Web : ouvrir `index.html` (ou Live Server dans VS Code).

### Mode « modèle de langage » du RAG (API Groq)
1. Créer une clé sur https://console.groq.com › **API Keys** › *Create API Key* (elle commence par `gsk_`).
2. Au choix :
   - **page web** : coller la clé dans le champ prévu (elle n'est jamais enregistrée) ;
   - **serveur relais (recommandé)** : la clé reste côté serveur
     ```bash
     export GROQ_API_KEY=gsk_...          # PowerShell : $env:GROQ_API_KEY="gsk_..."
     python python/serveur_rag.py         # puis ouvrir http://localhost:8000
     ```
   - **ligne de commande** : `python python/rag.py docs/cours_ia_chapitre1.md --llm`
   - **CI GitHub** : secret de dépôt `GROQ_API_KEY` (Settings › Secrets and variables › Actions).
3. Modèle par défaut : `openai/gpt-oss-120b` (modifiable ; liste à jour : https://console.groq.com/docs/models).

**Ne jamais committer une clé** (`.env` est dans `.gitignore`). Clé publiée par erreur → la révoquer dans la console Groq.

## CI/CD
`.github/workflows/ci-cd.yml` : entraînement du modèle + tests + recette locale à chaque push,
déploiement sur GitHub Pages depuis `main`, puis recette automatique sur le site en ligne.
