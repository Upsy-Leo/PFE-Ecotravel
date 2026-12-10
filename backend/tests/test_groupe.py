"""Tests du nombre de voyageurs : un, deux, cinq et six voyageurs, dont le cas de la voiture."""

import copy
import json
import unittest
from unittest import mock

import pytest

from backend import groupe, serveur, voyage
from backend.adaptateurs import commun
from backend.comparateur import ErreurDemande, comparer, comparer_voyage
from backend.moteur_co2 import charger_niveaux
from backend.tests.outils import LYON, PARIS, TestAdaptateur, couper_marche_et_velo
from backend.tests.test_comparateur import CLES, DATE, fausses_sources

PLACES = {"voiture": 5}  # réglage d'essai, écrit ici pour que les tests ne dépendent pas du fichier


@pytest.fixture(autouse=True)
def quatre_premiers_modes(monkeypatch):
    """Ces tests portent sur l'avion, le train, le car et la voiture (voir outils.couper_marche_et_velo)."""
    couper_marche_et_velo(monkeypatch)


def option(mode, co2_kg, prix_min, prix_max, distance_km=500, incertitude=None, indicatif=None):
    """Une option réduite aux champs que lit le calcul du groupe."""
    return {
        "mode": mode, "distance_km": distance_km, "duree_min": 300, "prix_min": prix_min, "prix_max": prix_max,
        "co2_kg": co2_kg, "intensite_g_pkm": co2_kg / distance_km * 1000, "niveau": "?",
        "incertitude": incertitude, "source": {"co2": "Facteur d'essai", "prix": "Barème d'essai"},
        "co2_indicatif": {"co2_kg": indicatif, "intensite_g_pkm": indicatif / distance_km * 1000, "source": "Autre méthode"} if indicatif else None,
        "remarques": [],
    }


def options_d_essai():
    """Train : 1 kg, 20 à 100 €. Avion : 100 kg (indicatif 60). Voiture : 55 kg par véhicule (110 g/km), 50 à 140 €."""
    return [
        option("train", 1.0, 20, 100, incertitude=[0.8, 12.0]),
        option("avion", 100.0, 30, 150, incertitude=[60.0, 140.0], indicatif=60.0),
        option("voiture", 55.0, 50, 140, incertitude=[50.0, 110.0]),
    ]


def appliquer(voyageurs):
    train, avion, voiture = groupe.appliquer(options_d_essai(), voyageurs, PLACES)
    return train, avion, voiture


class TestLireVoyageurs(unittest.TestCase):
    def test_de_1_a_9(self):
        self.assertEqual([groupe.lire_voyageurs(str(n), 9) for n in range(1, 10)], list(range(1, 10)))
        self.assertEqual(groupe.lire_voyageurs(4, 9), 4)  # un nombre déjà lu est accepté

    def test_absent_ou_vide_une_personne(self):
        self.assertEqual((groupe.lire_voyageurs(None, 9), groupe.lire_voyageurs("", 9), groupe.lire_voyageurs("  ", 9)), (1, 1, 1))

    def test_valeurs_refusees_avec_un_message_clair(self):
        for texte in ("0", "10", "-1", "2,5", "2.5", "deux", "1e1", "²"):
            with self.subTest(texte=texte):
                with self.assertRaises(ValueError) as contexte:
                    groupe.lire_voyageurs(texte, 9)
                self.assertEqual(str(contexte.exception), "Le nombre de voyageurs doit être un nombre entier de 1 à 9.")

    def test_reglage_dans_le_bareme_et_a_valider(self):
        bareme = json.loads(commun.FICHIER_BAREME.read_text(encoding="utf-8"))
        self.assertEqual(bareme["statut"], "à valider")
        self.assertIn("à valider", bareme["groupe"]["hypothese"])
        reglages = groupe.charger_reglages()
        self.assertEqual(reglages["voyageurs_max"], bareme["groupe"]["voyageurs_max"])
        self.assertEqual(reglages["places_par_vehicule"], bareme["groupe"]["places_par_vehicule"])
        self.assertEqual(list(reglages["places_par_vehicule"]), ["voiture"])  # seul mode compté par véhicule


class TestNombreDeVehicules(unittest.TestCase):
    def test_arrondi_au_superieur(self):
        self.assertEqual([groupe.nombre_de_vehicules(n, 5) for n in (1, 2, 5, 6, 9)], [1, 1, 1, 2, 2])
        self.assertEqual([groupe.nombre_de_vehicules(n, 4) for n in (4, 5, 8, 9)], [1, 2, 2, 3])


class TestAppliquer(unittest.TestCase):
    def test_un_voyageur_rien_ne_change(self):
        avant = options_d_essai()
        apres = groupe.appliquer(copy.deepcopy(avant), 1, PLACES)
        for reference, resultat in zip(avant, apres):
            with self.subTest(mode=reference["mode"]):
                sans_groupe = {cle: valeur for cle, valeur in resultat.items() if cle != "groupe"}
                self.assertEqual(sans_groupe, reference)  # aucune valeur par personne ne bouge
                # Le groupe d'une personne répète les valeurs de l'option.
                self.assertEqual(resultat["groupe"]["voyageurs"], 1)
                for cle in ("prix_min", "prix_max", "co2_kg", "incertitude"):
                    self.assertEqual(resultat["groupe"][cle], reference[cle])
        self.assertEqual([o["groupe"]["vehicules"] for o in apres], [None, None, 1])

    def test_modes_comptes_par_personne_groupe_fois_n(self):
        for voyageurs in (2, 5, 6):
            with self.subTest(voyageurs=voyageurs):
                train, avion, _ = appliquer(voyageurs)
                # La valeur par personne ne change pas…
                self.assertEqual((train["co2_kg"], train["prix_min"], train["prix_max"], train["incertitude"]), (1.0, 20, 100, [0.8, 12.0]))
                self.assertEqual(train["remarques"], [])
                self.assertEqual(train["source"]["co2"], "Facteur d'essai")
                # … le groupe vaut n fois une personne : prix, CO2, fourchette, valeur indicative.
                self.assertAlmostEqual(train["groupe"]["co2_kg"], 1.0 * voyageurs)
                self.assertEqual((train["groupe"]["prix_min"], train["groupe"]["prix_max"]), (20 * voyageurs, 100 * voyageurs))
                self.assertAlmostEqual(train["groupe"]["incertitude"][1], 12.0 * voyageurs)
                self.assertIsNone(train["groupe"]["vehicules"])
                self.assertIsNone(train["groupe"]["co2_indicatif_kg"])
                self.assertAlmostEqual(avion["groupe"]["co2_kg"], 100.0 * voyageurs)
                self.assertAlmostEqual(avion["groupe"]["co2_indicatif_kg"], 60.0 * voyageurs)
                self.assertEqual(avion["co2_indicatif"]["co2_kg"], 60.0)  # par personne : inchangée

    def test_voiture_deux_voyageurs_un_vehicule(self):
        _, _, voiture = appliquer(2)
        self.assertEqual((voiture["groupe"]["vehicules"], voiture["groupe"]["places_par_vehicule"]), (1, 5))
        # Le groupe émet et paie ce qu'émet et coûte un véhicule ; chacun en porte la moitié.
        self.assertAlmostEqual(voiture["groupe"]["co2_kg"], 55.0)
        self.assertAlmostEqual(voiture["co2_kg"], 27.5)
        self.assertAlmostEqual(voiture["intensite_g_pkm"], 55.0)
        self.assertAlmostEqual(voiture["groupe"]["prix_min"], 50)
        self.assertAlmostEqual(voiture["groupe"]["prix_max"], 140)
        self.assertAlmostEqual(voiture["prix_min"], 25)
        self.assertAlmostEqual(voiture["prix_max"], 70)
        self.assertAlmostEqual(voiture["incertitude"][0], 25.0)
        self.assertAlmostEqual(voiture["groupe"]["incertitude"][1], 110.0)

    def test_voiture_cinq_voyageurs_un_vehicule_plein(self):
        _, _, voiture = appliquer(5)
        self.assertEqual(voiture["groupe"]["vehicules"], 1)
        self.assertAlmostEqual(voiture["groupe"]["co2_kg"], 55.0)
        self.assertAlmostEqual(voiture["co2_kg"], 11.0)
        self.assertAlmostEqual(voiture["intensite_g_pkm"], 22.0)
        self.assertAlmostEqual(voiture["prix_max"], 28)

    def test_voiture_six_voyageurs_deux_vehicules(self):
        _, _, voiture = appliquer(6)
        self.assertEqual(voiture["groupe"]["vehicules"], 2)
        self.assertAlmostEqual(voiture["groupe"]["co2_kg"], 110.0)  # deux véhicules
        self.assertAlmostEqual(voiture["co2_kg"], 110.0 / 6)
        self.assertAlmostEqual(voiture["groupe"]["prix_min"], 100)
        self.assertAlmostEqual(voiture["prix_min"], 100 / 6)
        # À six, chacun émet plus qu'à cinq : la sixième personne impose une seconde voiture.
        self.assertGreater(voiture["co2_kg"], appliquer(5)[2]["co2_kg"])

    def test_niveau_de_la_voiture_sur_l_intensite_par_personne(self):
        niveaux = charger_niveaux()
        lettres = {}
        for voyageurs in (1, 2, 5, 6):
            voiture = groupe.appliquer(options_d_essai(), voyageurs, PLACES, niveaux)[2]
            lettres[voyageurs] = (round(voiture["intensite_g_pkm"], 1), voiture["niveau"])
        # 110 g/km seul (C), 55 à deux (C), 22 à cinq (B), 36,7 à six dans deux voitures (B).
        self.assertEqual(lettres[2], (55.0, "C"))
        self.assertEqual(lettres[5], (22.0, "B"))
        self.assertEqual(lettres[6], (36.7, "B"))
        self.assertEqual(lettres[1][0], 110.0)  # un voyageur : l'intensité n'est pas recalculée

    def test_la_voiture_le_dit_dans_ses_sources_et_ses_remarques(self):
        _, _, voiture = appliquer(6)
        self.assertEqual(voiture["remarques"], [
            "6 voyageurs dans 2 véhicules (voiture, 5 places par véhicule) : le CO₂ et le prix (carburant, péages) "
            "sont ceux des véhicules, partagés entre les voyageurs."])
        self.assertEqual(voiture["source"]["co2"], "Facteur d'essai ; 2 véhicules pour 6 voyageurs (5 places par véhicule, convention à valider)")
        self.assertIn("2 véhicules pour 6 voyageurs", voiture["source"]["prix"])
        self.assertIn("2 voyageurs dans 1 véhicule (voiture", appliquer(2)[2]["remarques"][0])
        self.assertEqual(appliquer(1)[2]["remarques"], [])  # seul : rien à expliquer

    def test_le_groupe_vaut_toujours_n_fois_une_personne(self):
        # Vrai pour tous les modes, voiture comprise : le classement par personne et le
        # classement du groupe sont donc les mêmes.
        for voyageurs in (1, 2, 5, 6):
            for resultat in appliquer(voyageurs):
                with self.subTest(voyageurs=voyageurs, mode=resultat["mode"]):
                    self.assertAlmostEqual(resultat["groupe"]["co2_kg"], resultat["co2_kg"] * voyageurs)
                    self.assertAlmostEqual(resultat["groupe"]["prix_min"], resultat["prix_min"] * voyageurs)

    def test_total_d_un_voyage_pour_le_groupe(self):
        train, _, voiture = appliquer(6)
        total = voyage.totaliser([train, voiture], attente_min=60, budget=None)
        # Par personne : 1 kg en train + 110 ÷ 6 en voiture. Pour le groupe : 6 + 110.
        self.assertAlmostEqual(total["co2_kg"], 1.0 + 110.0 / 6)
        self.assertEqual(total["groupe"]["voyageurs"], 6)
        self.assertAlmostEqual(total["groupe"]["co2_kg"], 116.0)
        self.assertAlmostEqual(total["groupe"]["prix_min"], 20 * 6 + 100)
        self.assertAlmostEqual(total["groupe"]["incertitude"][0], 0.8 * 6 + 100.0)
        # Le niveau du voyage reste celui d'une personne : 19,3 kg sur 1 000 km.
        self.assertAlmostEqual(total["intensite_g_pkm"], (1.0 + 110.0 / 6) / 1000 * 1000)
        self.assertEqual(total["niveau"], "B")


class TestComparerAPlusieurs(TestAdaptateur):
    def comparer(self, voyageurs):
        resultat = comparer_voyage([{"cle": "depart", "nom": "Paris", "point": f"{PARIS[0]},{PARIS[1]}"},
                                    {"cle": "arrivee", "nom": "Lyon", "point": f"{LYON[0]},{LYON[1]}"}], DATE, CLES, voyageurs=voyageurs)
        return resultat, {o["mode"]: o for o in resultat["segments"][0]["options"]}

    def test_un_voyageur_meme_reponse_que_sans_le_parametre(self):
        self.simuler_sources(fausses_sources)
        self.comparer(None)  # premier appel : remplit le cache (les sources disent ensuite « cache du… »)
        sans, _ = self.comparer(None)
        avec, options = self.comparer("1")
        self.assertEqual(json.dumps(sans, sort_keys=True), json.dumps(avec, sort_keys=True))
        self.assertEqual(avec["voyageurs"], 1)
        # Et les valeurs sont celles de la fonction « comparer », que les tests existants contrôlent.
        simple = comparer("Paris", "Lyon", DATE, CLES, f"{PARIS[0]},{PARIS[1]}", f"{LYON[0]},{LYON[1]}")
        self.assertEqual([o["co2_kg"] for o in simple["options"]], [o["co2_kg"] for o in avec["segments"][0]["options"]])
        self.assertFalse(any("voyageurs" in texte for texte in avec["avertissements"]))

    def test_aucun_appel_de_plus_aux_sources(self):
        faux_appel = self.simuler_sources(fausses_sources)
        self.comparer(1)
        appels = faux_appel.call_count
        for voyageurs in (2, 5, 6):
            self.comparer(voyageurs)
        self.assertEqual(faux_appel.call_count, appels)  # tout vient du cache : distance et durée ne changent pas

    def test_deux_cinq_et_six_voyageurs(self):
        self.simuler_sources(fausses_sources)
        _, seul = self.comparer(1)
        for voyageurs, vehicules in ((2, 1), (5, 1), (6, 2)):
            with self.subTest(voyageurs=voyageurs):
                resultat, options = self.comparer(voyageurs)
                self.assertEqual(resultat["voyageurs"], voyageurs)
                for mode in ("avion", "train", "bus"):
                    self.assertEqual(options[mode]["co2_kg"], seul[mode]["co2_kg"])  # par personne : inchangé
                    self.assertEqual(options[mode]["niveau"], seul[mode]["niveau"])
                    self.assertAlmostEqual(options[mode]["groupe"]["co2_kg"], seul[mode]["co2_kg"] * voyageurs)
                    self.assertAlmostEqual(options[mode]["groupe"]["prix_max"], seul[mode]["prix_max"] * voyageurs)
                    self.assertEqual(options[mode]["duree_min"], seul[mode]["duree_min"])
                voiture = options["voiture"]
                self.assertEqual(voiture["groupe"]["vehicules"], vehicules)
                self.assertAlmostEqual(voiture["groupe"]["co2_kg"], seul["voiture"]["co2_kg"] * vehicules)
                self.assertAlmostEqual(voiture["co2_kg"], seul["voiture"]["co2_kg"] * vehicules / voyageurs)
                self.assertAlmostEqual(voiture["groupe"]["prix_min"], seul["voiture"]["prix_min"] * vehicules)
                self.assertEqual((voiture["distance_km"], voiture["duree_min"]), (seul["voiture"]["distance_km"], seul["voiture"]["duree_min"]))
                # La valeur indicative de l'avion suit le groupe.
                self.assertAlmostEqual(options["avion"]["groupe"]["co2_indicatif_kg"], seul["avion"]["co2_indicatif"]["co2_kg"] * voyageurs)
                self.assertTrue(any(texte.startswith(f"Pour {voyageurs} voyageurs") for texte in resultat["avertissements"]))
                json.dumps(resultat)

    def test_classement_phrases_et_raccourcis_suivent_les_valeurs_par_personne(self):
        self.simuler_sources(fausses_sources)
        _, seul = self.comparer(1)
        resultat, options = self.comparer(5)
        # Seul, la voiture (51 kg) émet plus que le car (15 kg) ; à cinq, moins (10 kg par personne).
        self.assertGreater(seul["voiture"]["reperes"]["rang_co2"], seul["bus"]["reperes"]["rang_co2"])
        self.assertLess(options["voiture"]["reperes"]["rang_co2"], options["bus"]["reperes"]["rang_co2"])
        rangs = sorted(options.values(), key=lambda o: o["co2_kg"])
        self.assertEqual([o["reperes"]["rang_co2"] for o in rangs], [1, 2, 3, 4])
        # La phrase de la voiture est recalculée sur sa valeur par personne.
        rapport = options["avion"]["co2_kg"] / options["voiture"]["co2_kg"]
        self.assertIn(f"{voyage.reperes.ecrire_nombre(rapport)} fois moins", options["voiture"]["reperes"]["comparaison"])
        self.assertNotEqual(options["voiture"]["reperes"]["comparaison"], seul["voiture"]["reperes"]["comparaison"])
        # Les totaux des raccourcis portent les valeurs du groupe.
        sobre = resultat["raccourcis"]["moins_emetteur"]
        self.assertEqual(sobre["groupe"]["voyageurs"], 5)
        self.assertAlmostEqual(sobre["groupe"]["co2_kg"], sobre["co2_kg"] * 5)
        self.assertAlmostEqual(resultat["plus_emetteur"]["groupe"]["co2_kg"], options["avion"]["co2_kg"] * 5)

    def test_le_moins_cher_peut_changer_a_plusieurs(self):
        self.simuler_sources(fausses_sources)
        seul, _ = self.comparer(1)
        a_cinq, options = self.comparer(5)
        self.assertNotEqual(seul["raccourcis"]["moins_cher"]["modes"], ["voiture"])
        # À cinq dans une voiture, la part de chacun est la plus basse : milieu de fourchette le plus petit.
        milieux = {mode: (o["prix_min"] + o["prix_max"]) / 2 for mode, o in options.items()}
        self.assertEqual(a_cinq["raccourcis"]["moins_cher"]["modes"], [min(milieux, key=milieux.get)])

    def test_valeur_fausse_refusee_avant_toute_source(self):
        faux_appel = self.simuler_sources(fausses_sources)
        for valeur in ("0", "10", "deux", "2,5"):
            with self.subTest(valeur=valeur):
                with self.assertRaises(ErreurDemande) as contexte:
                    self.comparer(valeur)
                self.assertEqual(contexte.exception.code, 400)
                self.assertIn("nombre entier de 1 à 9", str(contexte.exception))
        faux_appel.assert_not_called()


class TestRouteVoyageurs(TestAdaptateur):
    DEMANDE = {"depart": "Paris, France", "depart_point": "2.3522,48.8566", "arrivee": "Lyon, Rhône, France",
               "arrivee_point": "4.8357,45.764", "date": DATE}

    def test_parametre_voyageurs(self):
        self.simuler_sources(fausses_sources)
        code, reponse = serveur.repondre_a_comparer({**self.DEMANDE, "voyageurs": "6"}, CLES)
        self.assertEqual(code, 200)
        self.assertEqual(reponse["voyageurs"], 6)
        self.assertEqual(reponse["places_par_vehicule"], groupe.charger_reglages()["places_par_vehicule"])
        code, reponse = serveur.repondre_a_comparer(self.DEMANDE, CLES)
        self.assertEqual((code, reponse["voyageurs"]), (200, 1))  # absent : une personne

    def test_valeur_fausse_message_clair(self):
        with mock.patch.object(commun, "appeler_json") as faux_appel:
            code, reponse = serveur.repondre_a_comparer({**self.DEMANDE, "voyageurs": "12"}, CLES)
        self.assertEqual(code, 400)
        self.assertEqual(reponse["erreur"], "Le nombre de voyageurs doit être un nombre entier de 1 à 9.")
        faux_appel.assert_not_called()


if __name__ == "__main__":
    unittest.main()
