"""
evaluation.py — Règles de validation des modules (version Python)
Même logique que js/regles.js. Lancer :  python python/evaluation.py
"""
from dataclasses import dataclass, field

MODULES = [
    ("CONC", "Conception", 75),
    ("IA", "Intelligence Artificielle", 45),
    ("PY", "Programmation Python", 45),
    ("JAVA", "Programmation Java", 75),
    ("SEC", "Sécurité", 45),
    ("OS", "Systèmes d'exploitation", 60),
]

SEUIL_ABSENCE = 0.15        # > 15 % de la charge horaire => échec
SEUIL_ALERTE_ABSENCE = 0.10  # > 10 % => avertissement
NOTE_VALIDATION = 60         # note /100


@dataclass
class ResultatModule:
    code: str
    nom: str
    heures: int
    note: float
    absences: float
    absence_max: float
    statut: str
    action: str
    alertes: list = field(default_factory=list)

    @property
    def valide(self) -> bool:
        return self.statut == "VALIDE"


def absence_max(heures: int) -> float:
    return round(heures * SEUIL_ABSENCE, 2)


def evaluer_module(code, nom, heures, note, absences) -> ResultatModule:
    if not 0 <= note <= 100:
        raise ValueError(f"Note invalide pour {nom} : {note}")
    if absences < 0:
        raise ValueError(f"Absences invalides pour {nom} : {absences}")

    maxi = absence_max(heures)
    alertes = []
    if absences > maxi:
        statut, action = "ECHEC_ABSENCE", f"Échec : absences > 15 % ({absences}h / max {maxi}h)"
        alertes.append(f"[ÉCHEC] {nom} : seuil d'absence dépassé, module non validé.")
    elif note >= NOTE_VALIDATION:
        statut, action = "VALIDE", "Module validé"
    elif note >= 58:
        statut, action = "RACHAT", "Rachat (note entre 58 et 60)"
    elif note >= 53:
        statut, action = "RATTRAPAGE", "Rattrapage (note entre 53 et 58)"
    elif note >= 40:
        statut, action = "COMPLEMENT_12H", "12h de complément de cours (note entre 40 et 53)"
    else:
        statut, action = "ACCELERE_20H", "20h de cours accéléré (note < 40)"

    if statut != "ECHEC_ABSENCE" and absences / heures > SEUIL_ALERTE_ABSENCE:
        alertes.append(f"[ATTENTION] {nom} : {absences}h d'absence, attention le maximum est {maxi}h.")
    if statut not in ("VALIDE", "ECHEC_ABSENCE"):
        alertes.append(f"[ACTION] {nom} : {action}.")
    return ResultatModule(code, nom, heures, note, absences, maxi, statut, action, alertes)


def evaluer_etudiant(saisies: dict) -> dict:
    """saisies = {"CONC": (note, absences), "IA": (...), ...}"""
    resultats = [evaluer_module(c, n, h, *saisies[c]) for c, n, h in MODULES]
    total = len(resultats)
    nb_valides = sum(r.valide for r in resultats)
    nb_echec_abs = sum(r.statut == "ECHEC_ABSENCE" for r in resultats)
    moyenne = round(sum(r.note for r in resultats) / total, 2)
    ratio = nb_valides / total

    if nb_valides == total:
        decision = "ADMIS"
    elif ratio < 0.5:
        decision = "REDOUBLEMENT"
    else:
        decision = "REFUS_TECHNIQUE"

    # La probabilité de redoublement est calculée par le modèle IA (ia_modele.py)
    alertes = [a for r in resultats for a in r.alertes]
    if decision != "ADMIS" and 58 <= moyenne < 60:
        alertes.insert(0, f"[INFO] Moyenne générale {moyenne} % (entre 58 et 60) : rachat global possible.")

    return {"resultats": resultats, "nb_valides": nb_valides, "total": total,
            "moyenne": moyenne, "decision": decision, "nb_echec_absence": nb_echec_abs,
            "alertes": alertes}


def afficher_bilan(nom: str, bilan: dict) -> None:
    print(f"\n===== Bilan de {nom} =====")
    print(f"{'Module':<28}{'Note':>6}{'Abs':>7}{'Max':>7}  Statut")
    for r in bilan["resultats"]:
        print(f"{r.nom:<28}{r.note:>6}{r.absences:>7}{r.absence_max:>7}  {r.statut}")
    print(f"Moyenne : {bilan['moyenne']} %  | Validés : {bilan['nb_valides']}/{bilan['total']}")
    print(f"Décision : {bilan['decision']}")
    for a in bilan["alertes"]:
        print("  ", a)


if __name__ == "__main__":
    exemples = {
        "Sara":    {"CONC": (78, 4), "IA": (82, 2), "PY": (90, 0), "JAVA": (71, 6), "SEC": (65, 3), "OS": (69, 5)},
        "Youssef": {"CONC": (62, 5), "IA": (59, 2), "PY": (74, 1), "JAVA": (55, 8), "SEC": (66, 4), "OS": (47, 6)},
        "Karim":   {"CONC": (45, 14), "IA": (38, 8), "PY": (61, 2), "JAVA": (52, 12), "SEC": (57, 3), "OS": (30, 10)},
    }
    for nom, saisies in exemples.items():
        afficher_bilan(nom, evaluer_etudiant(saisies))
