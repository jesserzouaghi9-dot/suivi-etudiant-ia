"""Tests du modèle IA et du RAG — lancés par la CI"""
import os
import unittest

from ia_modele import EXEMPLES, charger_modele, generer_historique, predire, variables
from rag import Index, decouper, generer_local, lire_document, rechercher

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COURS = os.path.join(RACINE, "docs", "cours_ia_chapitre1.md")


class TestModeleIA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modele = charger_modele()

    def test_qualite_minimale(self):
        m = self.modele["metriques"]
        self.assertGreaterEqual(m["exactitude"], 0.80)   # seuil d'acceptation du modèle
        self.assertGreaterEqual(m["auc"], 0.85)

    def test_coherence_des_poids(self):
        w = self.modele["poids"]
        self.assertTrue(all(x <= 0 for x in w[:6]), "une note ne doit pas augmenter le risque")
        self.assertTrue(all(x >= 0 for x in w[6:12]), "une absence ne doit pas diminuer le risque")

    def test_15_variables(self):
        self.assertEqual(len(variables(EXEMPLES["Sara"])), 15)
        self.assertEqual(len(self.modele["poids"]), 15)

    def test_ordre_des_risques(self):
        p = {n: predire(self.modele, s)["probabilite"] for n, s in EXEMPLES.items()}
        self.assertLess(p["Sara"], p["Youssef"])
        self.assertLess(p["Youssef"], p["Karim"])
        self.assertEqual(predire(self.modele, EXEMPLES["Sara"])["niveau"], "FAIBLE")
        self.assertEqual(predire(self.modele, EXEMPLES["Karim"])["niveau"], "ÉLEVÉ")

    def test_absences_augmentent_le_risque(self):
        s = dict(EXEMPLES["Youssef"])
        avant = predire(self.modele, s)["probabilite"]
        s["JAVA"] = (55, 12)   # dépasse 11,25 h
        self.assertGreater(predire(self.modele, s)["probabilite"], avant)

    def test_valeurs_de_verification(self):
        for nom, s in EXEMPLES.items():
            self.assertAlmostEqual(predire(self.modele, s)["probabilite"], self.modele["verification"][nom], places=1)

    def test_generation_reproductible(self):
        a, b = generer_historique(50), generer_historique(50)
        self.assertEqual(a, b)


class TestRAG(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Index(decouper(lire_document(COURS)))

    def test_decoupage_par_section(self):
        self.assertGreaterEqual(len(self.index.passages), 9)
        self.assertTrue(all(c["titre"] for c in self.index.passages))

    def test_recherche_pertinente(self):
        top = rechercher(self.index, "Qu'est-ce que le surapprentissage ?", 2)[0]
        self.assertIn("Surapprentissage", top["titre"])
        top = rechercher(self.index, "précision et rappel", 2)[0]
        self.assertIn("Évaluer", top["titre"])

    def test_resume_local(self):
        res = generer_local(self.index, "Résume le cours", rechercher(self.index, "Résume le cours", 4))
        self.assertEqual(len(res), 5)
        self.assertTrue(all(r.rstrip().endswith("]") for r in res))   # chaque phrase cite sa source

    def test_question_sans_rapport(self):
        self.assertEqual(rechercher(self.index, "recette du couscous", 3), [])


if __name__ == "__main__":
    unittest.main()
