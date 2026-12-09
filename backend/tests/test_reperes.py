"""Tests des repères de lecture du CO2 : libellés, classement, phrase de comparaison, budget annuel."""

import json
import tempfile
import unittest
from pathlib import Path

from backend import reperes
from backend.moteur_co2 import charger_niveaux


def option(mode, co2_kg, niveau="C"):
    """Fabrique une option réduite aux champs lus par les repères."""
    return {"mode": mode, "co2_kg": co2_kg, "niveau": niveau}


def paris_lyon():
    # Valeurs réelles du 24 novembre 2026, arrondies.
    return [option("avion", 88.0, "E"), option("train", 1.0, "A"), option("bus", 15.6, "B"), option("voiture", 51.4, "C")]


class TestNiveaux(unittest.TestCase):
    def test_chaque_niveau_a_une_lettre_et_un_libelle_en_mots(self):
        niveaux = charger_niveaux()
        self.assertEqual([niveau["lettre"] for niveau in niveaux], ["A", "B", "C", "D", "E"])
        for niveau in niveaux:
            with self.subTest(lettre=niveau["lettre"]):
                self.assertTrue(niveau["libelle"].strip())  # jamais la lettre ou la couleur seule
        self.assertEqual(len({niveau["libelle"] for niveau in niveaux}), 5)  # cinq libellés différents

    def test_libelle_du_niveau(self):
        self.assertEqual(reperes.libelle_du_niveau("A"), "très faible")
        self.assertEqual(reperes.libelle_du_niveau("E"), "très élevé")
        with self.assertRaises(ValueError):
            reperes.libelle_du_niveau("Z")


class TestClassement(unittest.TestCase):
    def test_du_moins_au_plus_emetteur(self):
        options = reperes.ajouter_reperes(paris_lyon(), budget=None)
        rangs = {o["mode"]: o["reperes"]["rang_co2"] for o in options}
        self.assertEqual(rangs, {"train": 1, "bus": 2, "voiture": 3, "avion": 4})

    def test_phrases(self):
        options = reperes.ajouter_reperes(paris_lyon(), budget=None)
        phrases = {o["mode"]: o["reperes"]["classement"] for o in options}
        self.assertEqual(phrases["train"], "1re option sur 4 : la moins émettrice.")
        self.assertEqual(phrases["bus"], "2e option sur 4, de la moins à la plus émettrice.")
        self.assertEqual(phrases["avion"], "4e option sur 4 : la plus émettrice.")

    def test_egalite_meme_rang(self):
        options = reperes.ajouter_reperes([option("bus", 20), option("voiture", 20), option("avion", 90)], budget=None)
        self.assertEqual([o["reperes"]["rang_co2"] for o in options], [1, 1, 3])

    def test_option_unique(self):
        seule = reperes.ajouter_reperes([option("avion", 1677, "D")], budget=None)[0]["reperes"]
        self.assertEqual(seule["classement"], "Seule option proposée pour ce trajet.")
        self.assertIsNone(seule["comparaison"])  # rien à comparer


class TestPhraseDeComparaison(unittest.TestCase):
    def phrases(self, options):
        return {o["mode"]: o["reperes"]["comparaison"] for o in reperes.ajouter_reperes(options, budget=None)}

    def test_option_a_zero_kg_avec_plusieurs_autres(self):
        # Avant la correction, ce cas levait ZeroDivisionError : la plus émettrice était
        # comparée à la moins émettrice, qui valait 0. Le mode « train » joue ici le mode sans émission.
        phrases = self.phrases([option("train", 0), option("bus", 15.6), option("voiture", 51.4), option("avion", 88.0)])
        self.assertEqual(phrases["train"], "N'émet pas de CO₂ à l'usage.")
        # Les autres se comparent entre elles, comme si l'option à 0 n'était pas là.
        sans_zero = self.phrases([option("bus", 15.6), option("voiture", 51.4), option("avion", 88.0)])
        self.assertEqual({mode: phrases[mode] for mode in sans_zero}, sans_zero)
        self.assertIn("le car", phrases["avion"])  # la plus émettrice se compare à la moins émettrice non nulle

    def test_option_a_zero_kg_et_une_seule_autre(self):
        phrases = self.phrases([option("train", 0), option("voiture", 51.4)])
        self.assertEqual(phrases["train"], "N'émet pas de CO₂ à l'usage.")
        self.assertIsNone(phrases["voiture"])  # aucune autre option qui émette : rien à comparer

    def test_deux_options_a_zero_kg(self):
        options = reperes.ajouter_reperes([option("train", 0), option("bus", 0), option("voiture", 51.4)], budget=None)
        self.assertEqual([o["reperes"]["comparaison"] for o in options[:2]], ["N'émet pas de CO₂ à l'usage."] * 2)
        self.assertEqual([o["reperes"]["rang_co2"] for o in options], [1, 1, 3])

    def test_toutes_les_options_a_zero_kg(self):
        phrases = self.phrases([option("train", 0), option("bus", 0)])
        self.assertEqual(set(phrases.values()), {"N'émet pas de CO₂ à l'usage."})

    def test_paris_lyon(self):
        phrases = self.phrases(paris_lyon())
        self.assertEqual(phrases["train"], "Émet 88 fois moins de CO₂ que l'avion sur ce trajet.")
        self.assertEqual(phrases["bus"], "Émet 5,6 fois moins de CO₂ que l'avion sur ce trajet.")
        # Moins du double d'écart : un pourcentage est plus parlant que « 1,7 fois ».
        self.assertEqual(phrases["voiture"], "Émet 42 % de CO₂ en moins que l'avion sur ce trajet.")
        # La plus émettrice est comparée à la moins émettrice.
        self.assertEqual(phrases["avion"], "Option la plus émettrice : 88 fois plus de CO₂ que le train sur ce trajet.")

    def test_la_reference_est_l_option_la_plus_emettrice_meme_sans_avion(self):
        phrases = self.phrases([option("train", 2.0), option("bus", 30.0), option("voiture", 100.0)])
        self.assertEqual(phrases["train"], "Émet 50 fois moins de CO₂ que la voiture sur ce trajet.")
        self.assertEqual(phrases["bus"], "Émet 3,3 fois moins de CO₂ que la voiture sur ce trajet.")
        self.assertEqual(phrases["voiture"], "Option la plus émettrice : 50 fois plus de CO₂ que le train sur ce trajet.")

    def test_ecart_faible_en_pourcentage(self):
        phrases = self.phrases([option("voiture", 100.0), option("avion", 150.0)])
        self.assertEqual(phrases["voiture"], "Émet 33 % de CO₂ en moins que l'avion sur ce trajet.")
        self.assertEqual(phrases["avion"], "Option la plus émettrice : 50 % de CO₂ en plus que la voiture sur ce trajet.")

    def test_ecart_negligeable(self):
        # Moins de 5 % d'écart : on ne prétend pas départager.
        phrases = self.phrases([option("voiture", 100.0), option("avion", 103.0)])
        self.assertEqual(phrases["voiture"], "Émet à peu près autant de CO₂ que l'avion sur ce trajet.")
        self.assertEqual(phrases["avion"], "Émet à peu près autant de CO₂ que la voiture sur ce trajet.")

    def test_la_phrase_suit_les_chiffres(self):
        # Calculée, jamais écrite à la main : si le CO2 change, la phrase change.
        avant = self.phrases([option("train", 1.0), option("avion", 88.0)])["train"]
        apres = self.phrases([option("train", 4.0), option("avion", 88.0)])["train"]
        self.assertIn("88 fois moins", avant)
        self.assertIn("22 fois moins", apres)


class TestBudgetCarbone(unittest.TestCase):
    def ecrire(self, contenu):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        chemin = Path(dossier.name) / "budget.json"
        chemin.write_text(json.dumps(contenu), encoding="utf-8")
        return chemin

    def test_le_fichier_du_projet_n_invente_pas_de_valeur(self):
        # Tant que l'équipe n'a pas fourni la valeur ET sa source, le repère est absent.
        contenu = json.loads(reperes.FICHIER_BUDGET.read_text(encoding="utf-8"))
        if contenu["valeur_kg_par_an"] is None or not contenu["source"]:
            self.assertIsNone(reperes.charger_budget())
            for o in reperes.ajouter_reperes(paris_lyon()):
                self.assertIsNone(o["reperes"]["part_budget_pct"])
        else:
            self.assertEqual(reperes.charger_budget()["valeur_kg_par_an"], contenu["valeur_kg_par_an"])

    def test_valeur_sans_source_refusee(self):
        for contenu in ({"valeur_kg_par_an": 2000, "source": None}, {"valeur_kg_par_an": 2000, "source": ""},
                        {"valeur_kg_par_an": None, "source": "Un organisme"}, {"valeur_kg_par_an": 0, "source": "Un organisme"},
                        {"valeur_kg_par_an": "2000", "source": "Un organisme"}):
            with self.subTest(contenu=contenu):
                self.assertIsNone(reperes.charger_budget(self.ecrire(contenu)))

    def test_valeur_et_source_fournies(self):
        budget = reperes.charger_budget(self.ecrire({"valeur_kg_par_an": 2000, "source": "Source d'essai"}))
        self.assertEqual(budget, {"valeur_kg_par_an": 2000, "source": "Source d'essai"})

    def test_part_du_budget(self):
        # Budget d'essai de 2 000 kg : 104 kg en représentent 5,2 % (l'exemple de la maquette).
        budget = {"valeur_kg_par_an": 2000, "source": "Source d'essai"}
        options = reperes.ajouter_reperes([option("avion", 104.0, "D"), option("train", 4.0, "A")], budget=budget)
        self.assertAlmostEqual(options[0]["reperes"]["part_budget_pct"], 5.2)
        self.assertAlmostEqual(options[1]["reperes"]["part_budget_pct"], 0.2)

    def test_un_long_vol_peut_depasser_le_budget(self):
        budget = {"valeur_kg_par_an": 1000, "source": "Source d'essai"}
        vol = reperes.ajouter_reperes([option("avion", 1677.0, "D")], budget=budget)[0]
        self.assertAlmostEqual(vol["reperes"]["part_budget_pct"], 167.7)


if __name__ == "__main__":
    unittest.main()
