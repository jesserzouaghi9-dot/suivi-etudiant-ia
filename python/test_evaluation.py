"""Tests unitaires — lancés par la CI : python -m unittest discover -s python -v"""
import unittest

from evaluation import absence_max, evaluer_module, evaluer_etudiant


def tous(note, absences=0):
    return {c: (note, absences) for c in ("CONC", "IA", "PY", "JAVA", "SEC", "OS")}


class TestAbsences(unittest.TestCase):
    def test_seuils_15_pourcent(self):
        self.assertEqual(absence_max(75), 11.25)
        self.assertEqual(absence_max(45), 6.75)
        self.assertEqual(absence_max(60), 9.0)

    def test_echec_si_absences_depassent_15(self):
        r = evaluer_module("JAVA", "Java", 75, 95, 11.5)
        self.assertEqual(r.statut, "ECHEC_ABSENCE")
        self.assertFalse(r.valide)

    def test_pile_au_seuil_reste_valide(self):
        self.assertTrue(evaluer_module("JAVA", "Java", 75, 80, 11.25).valide)


class TestNotes(unittest.TestCase):
    def test_paliers(self):
        cas = {60: "VALIDE", 59: "RACHAT", 58: "RACHAT", 55: "RATTRAPAGE", 53: "RATTRAPAGE",
               52: "COMPLEMENT_12H", 40: "COMPLEMENT_12H", 39.5: "ACCELERE_20H"}
        for note, statut in cas.items():
            with self.subTest(note=note):
                self.assertEqual(evaluer_module("IA", "IA", 45, note, 0).statut, statut)

    def test_note_invalide(self):
        with self.assertRaises(ValueError):
            evaluer_module("IA", "IA", 45, 120, 0)


class TestDecision(unittest.TestCase):
    def test_admis(self):
        b = evaluer_etudiant(tous(75))
        self.assertEqual(b["decision"], "ADMIS")

    def test_refus_technique(self):
        s = tous(70); s["JAVA"] = (55, 0); s["OS"] = (45, 0)
        b = evaluer_etudiant(s)
        self.assertEqual(b["decision"], "REFUS_TECHNIQUE")
        self.assertEqual(b["nb_valides"], 4)

    def test_exactement_50_pourcent_pas_redoublant(self):
        s = tous(70); s["CONC"] = s["IA"] = s["PY"] = (30, 0)
        self.assertEqual(evaluer_etudiant(s)["decision"], "REFUS_TECHNIQUE")

    def test_redoublement(self):
        b = evaluer_etudiant(tous(30))
        self.assertEqual(b["decision"], "REDOUBLEMENT")
        self.assertEqual(b["nb_valides"], 0)

    def test_rachat_global(self):
        s = tous(59)
        b = evaluer_etudiant(s)
        self.assertTrue(b["alertes"][0].startswith("[INFO]"))


if __name__ == "__main__":
    unittest.main()
