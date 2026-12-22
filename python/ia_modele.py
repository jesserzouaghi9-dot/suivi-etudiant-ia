"""
ia_modele.py — Modèle IA de prédiction du risque de redoublement
================================================================
Modèle : régression logistique (apprentissage supervisé), entraînée sur un
historique d'étudiants des promotions précédentes (données simulées ici).

  Entrées (15 variables) : 6 notes, 6 taux d'absence, moyenne,
                           nombre de modules validés, nombre d'échecs pour absences
  Sortie                 : probabilité que l'étudiant redouble (0 à 1)

Usage :
  python python/ia_modele.py --entrainer     # génère les données, entraîne, exporte
  python python/ia_modele.py                 # prédit le risque des 3 étudiants exemples

L'entraînement utilise numpy ; la prédiction n'utilise que la bibliothèque standard.
"""
import argparse
import csv
import json
import math
import os

from evaluation import MODULES, evaluer_etudiant

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHEMIN_JSON = os.path.join(RACINE, "model", "modele_ia.json")
CHEMIN_JS = os.path.join(RACINE, "model", "modele_ia.js")
CHEMIN_CSV = os.path.join(RACINE, "data", "historique_etudiants.csv")

CODES = [c for c, _, _ in MODULES]
NOMS = {c: n for c, n, _ in MODULES}
HEURES = {c: h for c, _, h in MODULES}

NOMS_VARIABLES = ([f"Note {NOMS[c]}" for c in CODES]
                  + [f"Absences {NOMS[c]}" for c in CODES]
                  + ["Moyenne générale", "Modules validés", "Modules perdus pour absences"])

# Sens attendu de l'effet de chaque variable sur le risque (contrainte de monotonie) :
# une meilleure note ne peut pas augmenter le risque, une absence ne peut pas le diminuer.
SIGNES = [-1] * 6 + [+1] * 6 + [-1, -1, +1]

EXEMPLES = {
    "Sara":    {"CONC": (78, 4), "IA": (82, 2), "PY": (90, 0), "JAVA": (71, 6), "SEC": (65, 3), "OS": (69, 5)},
    "Youssef": {"CONC": (62, 5), "IA": (59, 2), "PY": (74, 1), "JAVA": (55, 8), "SEC": (66, 4), "OS": (47, 6)},
    "Karim":   {"CONC": (45, 14), "IA": (38, 8), "PY": (61, 2), "JAVA": (52, 12), "SEC": (57, 3), "OS": (30, 10)},
}


# ---------------------------------------------------------------- variables
def variables(saisies: dict) -> list:
    """Transforme les notes/absences d'un étudiant en vecteur de 15 variables."""
    bilan = evaluer_etudiant(saisies)
    notes = [saisies[c][0] / 100 for c in CODES]
    # absences rapportées au seuil autorisé : 1.0 = pile 15 % de la charge
    absences = [saisies[c][1] / (0.15 * HEURES[c]) for c in CODES]
    nb_echec_abs = sum(r.statut == "ECHEC_ABSENCE" for r in bilan["resultats"])
    return notes + absences + [bilan["moyenne"] / 100, bilan["nb_valides"] / 6, nb_echec_abs / 6]


# ---------------------------------------------------------------- données
def generer_historique(n=4000, graine=2026):
    """Simule l'historique de n étudiants et leur devenir réel (a redoublé ou non)."""
    import numpy as np
    rng = np.random.default_rng(graine)
    lignes = []
    for _ in range(n):
        niveau = rng.normal(63, 13)                       # niveau général de l'étudiant
        assiduite = rng.normal(0, 1)                      # tendance à s'absenter
        saisies = {}
        for c in CODES:
            taux = max(0.0, rng.normal(0.06 + 0.04 * assiduite + max(0, 55 - niveau) / 300, 0.04))
            absences = round(min(taux, 0.4) * HEURES[c] * 2) / 2
            note = niveau + rng.normal(0, 9) - 40 * taux  # les absences font baisser la note
            saisies[c] = (round(float(np.clip(note, 0, 100)), 1), float(absences))
        bilan = evaluer_etudiant(saisies)
        d = bilan["decision"]
        if d == "REDOUBLEMENT":
            p = 0.97
        elif d == "ADMIS":
            p = 0.02
        else:  # refus technique : dépend de la réussite des rachats / rattrapages / compléments
            deficit = sum(max(0, 60 - n) for n, _ in saisies.values())
            perdus_abs = sum(r.statut == "ECHEC_ABSENCE" for r in bilan["resultats"])
            p = 1 / (1 + math.exp(-(-3.2 + 0.07 * deficit + 1.1 * perdus_abs + 0.6 * (6 - bilan["nb_valides"]))))
        redouble = int(rng.random() < p)
        lignes.append((saisies, redouble))
    return lignes


# ---------------------------------------------------------------- entraînement
def entrainer(lignes, iterations=3000, pas=0.3, l2=0.001):
    import numpy as np
    X = np.array([variables(s) for s, _ in lignes])
    y = np.array([r for _, r in lignes], dtype=float)
    moyenne, ecart = X.mean(axis=0), X.std(axis=0) + 1e-9
    Xn = (X - moyenne) / ecart

    rng = np.random.default_rng(0)
    idx = rng.permutation(len(y))
    coupe = int(0.8 * len(y))
    a, t = idx[:coupe], idx[coupe:]          # 80 % entraînement / 20 % test

    w, b = np.zeros(X.shape[1]), 0.0
    signes = np.array(SIGNES)
    for i in range(iterations):              # descente de gradient
        p = 1 / (1 + np.exp(-(Xn[a] @ w + b)))
        erreur = p - y[a]
        w -= pas * (Xn[a].T @ erreur / len(a) + l2 * w)
        b -= pas * erreur.mean()
        w = np.where(signes * w < 0, 0.0, w)  # contrainte de cohérence (monotonie)
        if i % 1000 == 0 or i == iterations - 1:
            perte = -np.mean(y[a] * np.log(p + 1e-12) + (1 - y[a]) * np.log(1 - p + 1e-12))
            print(f"  itération {i:>4}  perte (log-loss) = {perte:.4f}")

    p_test = 1 / (1 + np.exp(-(Xn[t] @ w + b)))
    pred = (p_test >= 0.5).astype(int)
    vp = int(((pred == 1) & (y[t] == 1)).sum()); vn = int(((pred == 0) & (y[t] == 0)).sum())
    fp = int(((pred == 1) & (y[t] == 0)).sum()); fn = int(((pred == 0) & (y[t] == 1)).sum())
    # AUC (probabilité qu'un redoublant ait un score plus élevé qu'un non-redoublant)
    pos, neg = p_test[y[t] == 1], p_test[y[t] == 0]
    auc = float((pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean())
    metriques = {
        "exactitude": round((vp + vn) / len(t), 4),
        "precision": round(vp / max(1, vp + fp), 4),
        "rappel": round(vp / max(1, vp + fn), 4),
        "auc": round(auc, 4),
        "matrice_confusion": {"VP": vp, "FP": fp, "FN": fn, "VN": vn},
        "n_entrainement": len(a), "n_test": len(t), "taux_redoublement": round(float(y.mean()), 4),
    }
    return {"type": "regression_logistique", "version": "1.0",
            "variables": NOMS_VARIABLES,
            "moyenne": [round(float(v), 6) for v in moyenne],
            "ecart_type": [round(float(v), 6) for v in ecart],
            "poids": [round(float(v), 6) for v in w], "biais": round(float(b), 6),
            "metriques": metriques}


# ---------------------------------------------------------------- prédiction
def libeller(saisies: dict, x: list) -> list:
    """Libellé lisible de chaque variable, avec la valeur de l'étudiant."""
    lib = [f"Note {NOMS[c]} = {saisies[c][0]}/100" for c in CODES]
    lib += [f"Absences {NOMS[c]} = {saisies[c][1]}h (max {round(0.15 * HEURES[c], 2)}h)" for c in CODES]
    lib += [f"Moyenne générale = {round(x[12] * 100, 2)} %", f"Modules validés = {round(x[13] * 6)}/6",
            f"Modules perdus pour absences = {round(x[14] * 6)}"]
    return lib


def charger_modele(chemin=CHEMIN_JSON) -> dict:
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def predire(modele: dict, saisies: dict) -> dict:
    """Probabilité de redoublement + facteurs qui expliquent la prédiction."""
    x = variables(saisies)
    z = [(xi - m) / s for xi, m, s in zip(x, modele["moyenne"], modele["ecart_type"])]
    contributions = [wi * zi for wi, zi in zip(modele["poids"], z)]
    score = sum(contributions) + modele["biais"]
    proba = 1 / (1 + math.exp(-score))
    niveau = "FAIBLE" if proba < 0.3 else ("MODÉRÉ" if proba < 0.7 else "ÉLEVÉ")
    libelles = libeller(saisies, x)
    facteurs = sorted(zip(libelles, contributions), key=lambda t: -t[1])
    return {"probabilite": round(proba * 100, 1), "niveau": niveau,
            "facteurs_risque": [(n, round(c, 2)) for n, c in facteurs if c > 0.05][:3],
            "facteurs_protection": [(n, round(c, 2)) for n, c in facteurs[::-1] if c < -0.05][:3]}


# ---------------------------------------------------------------- export
def exporter(modele, lignes):
    os.makedirs(os.path.dirname(CHEMIN_JSON), exist_ok=True)
    os.makedirs(os.path.dirname(CHEMIN_CSV), exist_ok=True)
    # valeurs de contrôle : le JavaScript doit retrouver exactement ces probabilités
    modele["verification"] = {nom: predire(modele, s)["probabilite"] for nom, s in EXEMPLES.items()}
    with open(CHEMIN_JSON, "w", encoding="utf-8") as f:
        json.dump(modele, f, ensure_ascii=False, indent=1)
    with open(CHEMIN_JS, "w", encoding="utf-8") as f:
        f.write("// Fichier généré par python/ia_modele.py --entrainer : ne pas modifier à la main\n")
        f.write("const MODELE_IA = " + json.dumps(modele, ensure_ascii=False) + ";\n")
        f.write('if (typeof module !== "undefined") module.exports = MODELE_IA;\n')
    with open(CHEMIN_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([f"note_{c}" for c in CODES] + [f"abs_{c}" for c in CODES] + ["a_redouble"])
        for s, r in lignes:
            w.writerow([s[c][0] for c in CODES] + [s[c][1] for c in CODES] + [r])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Modèle IA de risque de redoublement")
    ap.add_argument("--entrainer", action="store_true", help="générer les données et entraîner le modèle")
    args = ap.parse_args()

    if args.entrainer:
        print("1) Génération de l'historique (4000 étudiants)...")
        lignes = generer_historique()
        print("2) Entraînement de la régression logistique (80 % / 20 %)...")
        modele = entrainer(lignes)
        m = modele["metriques"]
        print("3) Évaluation sur le jeu de test :")
        print(f"  exactitude = {m['exactitude']:.1%}   précision = {m['precision']:.1%}"
              f"   rappel = {m['rappel']:.1%}   AUC = {m['auc']:.3f}")
        print(f"  matrice de confusion : {m['matrice_confusion']}")
        exporter(modele, lignes)
        print("4) Modèle exporté : model/modele_ia.json, model/modele_ia.js, data/historique_etudiants.csv")

    modele = charger_modele()
    for nom, saisies in EXEMPLES.items():
        r = predire(modele, saisies)
        print(f"{nom:<8} risque IA = {r['probabilite']:>5} %  ({r['niveau']})")
        for n, c in r["facteurs_risque"]:
            print(f"         + {n}  (contribution {c:+.2f})")
