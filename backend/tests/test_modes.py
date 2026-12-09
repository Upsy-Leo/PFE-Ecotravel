"""Tests de la liste centrale des modes (donnees/modes.json)."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend import modes
from backend.adaptateurs import commun
from backend.comparateur import comparer
from backend.moteur_co2 import charger_facteurs
from backend.tests.outils import TestAdaptateur
from backend.tests.test_comparateur import CLES, DATE, fausses_sources


def fichier_de_modes(liste):
    """Écrit une liste de modes dans un fichier temporaire et renvoie son chemin."""
    dossier = Path(tempfile.mkdtemp())
    chemin = dossier / "modes.json"
    chemin.write_text(json.dumps({"modes": liste}), encoding="utf-8")
    return chemin


MODE = {"id": "train", "nom": "Train", "article": "le train", "ordre": 1, "actif": True, "note_duree": "", "pictogramme": '<path d="M1 1"/>',
        "trait": {"couleur": "#244B3E", "tirets": "", "nom": "trait continu"}}


class TestListeDesModes(unittest.TestCase):
    def test_les_six_modes_actuels_dans_l_ordre_d_affichage(self):
        self.assertEqual(modes.identifiants_actifs(), ["train", "bus", "voiture", "avion", "velo", "marche"])
        self.assertEqual([mode["nom"] for mode in modes.modes_actifs()], ["Train", "Car", "Voiture", "Avion", "Vélo", "Marche"])

    def test_nom_et_article(self):
        self.assertEqual(modes.nom("bus"), "Car")
        self.assertEqual(modes.article("bus"), "le car")
        self.assertEqual(modes.article("avion"), "l'avion")
        with self.assertRaises(ValueError):
            modes.article("fusee")

    def test_chaque_mode_actif_a_un_facteur_et_un_bareme_de_prix(self):
        facteurs, prix = charger_facteurs(), commun.modes_du_bareme_de_prix()
        for identifiant in modes.identifiants_actifs():
            with self.subTest(mode=identifiant):
                self.assertIn(identifiant, facteurs)
                self.assertIn(identifiant, prix)

    def test_un_mode_actif_incomplet_est_refuse_avec_un_message_clair(self):
        tous = modes.identifiants_actifs()
        modes.verifier(tous, tous, tous)  # rien ne manque : pas d'erreur
        with self.assertRaises(ValueError) as erreur:
            modes.verifier(["train", "bus", "voiture"], tous, tous)
        self.assertIn("avion", str(erreur.exception))
        self.assertIn("fonction de recherche", str(erreur.exception))

    def test_ordre_et_modes_inactifs(self):
        chemin = fichier_de_modes([
            {**MODE, "trait": {**MODE["trait"], "tirets": "2 2"}, "id": "b", "ordre": 2},
            {**MODE, "trait": {**MODE["trait"], "tirets": "3 3"}, "id": "c", "ordre": 3, "actif": False},
            {**MODE, "id": "a", "ordre": 1},
        ])
        self.assertEqual([mode["id"] for mode in modes.charger_modes(chemin)], ["a", "b", "c"])
        self.assertEqual([mode["id"] for mode in modes.charger_modes(chemin) if mode["actif"]], ["a", "b"])

    def test_fichier_mal_rempli_refuse(self):
        sans_article = {cle: valeur for cle, valeur in MODE.items() if cle != "article"}
        cas = {
            "champ manquant": [sans_article],
            "identifiant en double": [MODE, MODE],
            "pictogramme avec un script": [{**MODE, "pictogramme": '<script>alert(1)</script>'}],
            "pictogramme avec un lien": [{**MODE, "pictogramme": '<a href="x"><path d="M1 1"/></a>'}],
            "trait sans couleur correcte": [{**MODE, "trait": {**MODE["trait"], "couleur": "red; x"}}],
            "tirets qui ne sont pas des nombres": [{**MODE, "trait": {**MODE["trait"], "tirets": "4,3"}}],
            "deux modes au même dessin de trait": [MODE, {**MODE, "id": "autre", "trait": {**MODE["trait"], "couleur": "#000000"}}],
        }
        for nom, liste in cas.items():
            with self.subTest(cas=nom), self.assertRaises(ValueError):
                modes.charger_modes(fichier_de_modes(liste))


class TestModesDansLaComparaison(TestAdaptateur):
    def test_la_reponse_contient_la_liste_des_modes(self):
        self.simuler_sources(fausses_sources)
        resultat = comparer("Paris", "Lyon", DATE, CLES)
        self.assertEqual([mode["id"] for mode in resultat["modes"]], ["train", "bus", "voiture", "avion", "velo", "marche"])
        for mode in resultat["modes"]:
            self.assertEqual(set(mode), set(modes.CHAMPS))
        json.dumps(resultat)

    def test_un_mode_inactif_n_est_ni_cherche_ni_annonce(self):
        faux_appel = self.simuler_sources(fausses_sources)
        with mock.patch.object(modes, "identifiants_actifs", return_value=["train", "bus", "voiture"]):
            resultat = comparer("Paris", "Lyon", DATE, CLES)
        self.assertEqual([option["mode"] for option in resultat["options"]], ["train", "bus", "voiture"])
        self.assertNotIn("avion", resultat["sans_option"])
        self.assertFalse(any("travelimpactmodel" in appel.args[0] for appel in faux_appel.call_args_list))


if __name__ == "__main__":
    unittest.main()
