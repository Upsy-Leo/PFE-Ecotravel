"""Tests de la comparaison et de la route /comparer, avec toutes les sources simulées."""

import json
import unittest
from datetime import timedelta
from unittest import mock

import pytest

from backend import serveur
from backend.adaptateurs import aeroports, commun, sncf, transitous
from backend.comparateur import ErreurDemande, _option_avion, comparer
from backend.moteur_co2 import releve_des_facteurs
from backend.tests.outils import LYON, PARIS, TestAdaptateur, couper_marche_et_velo, ville_geocodee


@pytest.fixture(autouse=True)
def quatre_premiers_modes(monkeypatch):
    """Ces tests portent sur l'avion, le train, le car et la voiture (voir outils.couper_marche_et_velo)."""
    couper_marche_et_velo(monkeypatch)

CLES = {"ORS_API_Key": "fausse-cle", "TIM_API_Key": "fausse-cle", "TRANSITOUS_CONTACT": "contact@exemple.fr"}
DATE = "2099-01-15"  # loin dans le futur : le test ne « périme » pas
POINT_BREST_FRANCE = "-4.4861,48.3904"  # « longitude,latitude », comme le site l'envoie
# Ce que le géocodage renvoie pour chaque nom. « Brest » a deux homonymes.
VILLES = {
    "Paris": [ville_geocodee("paris", "Paris", "Paris", "France", PARIS)],
    "Lyon": [ville_geocodee("lyon", "Lyon", "Rhône", "France", LYON)],
    "Brest": [
        ville_geocodee("whosonfirst:locality:421195835", "Brest", "Brest", "Biélorussie", [23.6884, 52.0976]),
        ville_geocodee("whosonfirst:locality:101750111", "Brest", "Finistère", "France", [-4.4861, 48.3904]),
    ],
}


# Paires d'aéroports pour lesquelles le faux Travel Impact Model répond « aucune estimation ».
# Avec "TOUS" dans l'ensemble, il n'a d'estimation pour aucune paire.
VOLS_INCONNUS = set()


def fausses_sources(url, corps=None, entetes=None):
    """Joue le rôle des quatre services, d'après l'adresse appelée."""
    if "pelias" in url:
        for ville, resultats in VILLES.items():
            if f"text={ville}" in url:
                return {"features": resultats}
        return {"features": []}
    if "directions" in url:
        if "radiuses" in corps:  # trajet entre une ville et son aéroport : 25 minutes
            return {"routes": [{"summary": {"distance": 20000.0, "duration": 1500.0}}]}
        return {"routes": [{"summary": {"distance": 465000.0, "duration": 16380.0}}]}
    if "transitous" in url:
        if "COACH" in url:
            return {"itineraries": [{"duration": 23280, "legs": [{"mode": "COACH"}]}]}
        return {"itineraries": [{"duration": 8400, "legs": [{"mode": "HIGHSPEED_RAIL"}]}]}
    if "travelimpactmodel" in url:
        # Une réponse par paire d'aéroports demandée, dans le même ordre. Par défaut, la
        # source connaît toutes les paires (60 kg), sauf celles de VOLS_INCONNUS.
        return {"typicalFlightEmissions": [
            {"market": trajet} if "TOUS" in VOLS_INCONNUS or (trajet["origin"], trajet["destination"]) in VOLS_INCONNUS
            else {"market": trajet, "emissionsGramsPerPax": {"economy": 60000}}
            for trajet in corps["markets"]
        ]}
    raise commun.ErreurSource(f"Adresse inattendue dans le test : {url.split('?')[0]}")


class TestComparer(TestAdaptateur):
    def test_quatre_options(self):
        self.simuler_sources(fausses_sources)
        resultat = comparer("Paris", "Lyon", DATE, CLES)

        self.assertEqual([option["mode"] for option in resultat["options"]], ["avion", "train", "bus", "voiture"])
        self.assertEqual(resultat["sans_option"], {})
        self.assertNotIn("a_preciser", resultat)  # une seule ville de chaque nom : pas de question
        self.assertEqual(resultat["depart"]["nom"], "Paris, France")
        self.assertEqual(resultat["arrivee"]["nom"], "Lyon, Rhône, France")
        self.assertEqual(resultat["date"], DATE)
        for option in resultat["options"]:
            with self.subTest(mode=option["mode"]):
                self.assertEqual(option["type_prix"], "indicatif")
                self.assertLess(option["prix_min"], option["prix_max"])
                self.assertIn(option["niveau"], "ABCDE")
                self.assertTrue(option["source"]["co2"])
        json.dumps(resultat)  # tout doit pouvoir partir en JSON

    def test_date_de_recuperation_des_facteurs_jointe_a_la_reponse(self):
        # Le site l'affiche sur chaque carte, à côté du CO2.
        self.simuler_sources(fausses_sources)
        facteurs = comparer("Paris", "Lyon", DATE, CLES)["facteurs"]
        self.assertEqual(facteurs, releve_des_facteurs())
        self.assertRegex(facteurs["date"], r"^\d{4}-\d{2}-\d{2}$")

    def test_reperes_de_lecture_joints_a_chaque_option(self):
        self.simuler_sources(fausses_sources)
        resultat = comparer("Paris", "Lyon", DATE, CLES)

        reperes_par_mode = {option["mode"]: option["reperes"] for option in resultat["options"]}
        self.assertEqual(reperes_par_mode["train"]["niveau_libelle"], "très faible")
        self.assertEqual(reperes_par_mode["train"]["rang_co2"], 1)
        self.assertEqual(reperes_par_mode["avion"]["rang_co2"], 4)
        self.assertIn("fois moins de CO₂ que l'avion", reperes_par_mode["train"]["comparaison"])
        self.assertIn("Option la plus émettrice", reperes_par_mode["avion"]["comparaison"])
        # Chaque option a une fourchette d'incertitude à afficher à côté de son CO2.
        for option in resultat["options"]:
            with self.subTest(mode=option["mode"]):
                bas, haut = option["incertitude"]
                self.assertLessEqual(bas, option["co2_kg"])
                self.assertGreaterEqual(haut, option["co2_kg"])
        # L'échelle complète accompagne la réponse, avec un libellé en mots par niveau.
        self.assertEqual([niveau["lettre"] for niveau in resultat["niveaux"]], ["A", "B", "C", "D", "E"])
        self.assertTrue(all(niveau["libelle"] for niveau in resultat["niveaux"]))
        self.assertIn("budget_carbone", resultat)
        json.dumps(resultat)

    def test_train_au_tarif_sncf(self):
        self.simuler_sources(fausses_sources)
        train = comparer("Paris", "Lyon", DATE, CLES)["options"][1]
        self.assertEqual((train["prix_min"], train["prix_max"]), (16.0, 115.0))
        self.assertIn("SNCF", train["source"]["prix"])

    def test_avion_calcule_avec_ademe_valeur_tim_indicative(self):
        self.simuler_sources(fausses_sources)
        avion = comparer("Paris", "Lyon", DATE, CLES)["options"][0]

        # Paire de calcul : Roissy et Lyon-Saint-Exupéry.
        self.assertIn("CDG", avion["source"]["distance"])
        self.assertIn("LYS", avion["source"]["distance"])
        # CO2 et niveau par le calcul ADEME (224,2 g/km sur un vol court : niveau E).
        self.assertAlmostEqual(avion["co2_kg"], avion["distance_km"] * 224.2 / 1000)
        self.assertEqual(avion["niveau"], "E")
        self.assertIn("ADEME", avion["source"]["co2"])
        # La valeur du Travel Impact Model accompagne l'option, sans servir au classement.
        self.assertAlmostEqual(avion["co2_indicatif"]["co2_kg"], 60.0)
        self.assertIn("Travel Impact Model", avion["co2_indicatif"]["source"])
        self.assertIn("Vol direct non vérifié", avion["remarques"][0])
        # Les aéroports possibles de chaque ville, du plus proche au plus loin, et la paire de calcul.
        possibles = avion["aeroports"]
        self.assertEqual([aeroport["iata"] for aeroport in possibles["depart"]], ["ORY", "CDG", "BVA"])
        self.assertEqual(possibles["paire_de_calcul"], ["CDG", "LYS"])
        orly, roissy, _ = possibles["depart"]
        self.assertEqual((orly["type"], orly["de_calcul"], roissy["de_calcul"]), ("grand", False, True))
        self.assertIn("Orly", orly["nom"])
        self.assertAlmostEqual(orly["distance_ville_km"], 14, delta=2)
        self.assertNotIn("acces_min", orly)  # le temps d'accès n'est estimé que pour la paire de calcul
        self.assertAlmostEqual(roissy["acces_min"], 25.0)
        self.assertEqual(roissy["acces_source"], "OpenRouteService")
        # Durée : 25 min pour chaque trajet vers l'aéroport au lieu du forfait de 45 min.
        self.assertAlmostEqual(avion["duree_min"], commun.estimer_duree_avion_min(avion["distance_km"]) - 2 * 45 + 2 * 25)
        self.assertIn("OpenRouteService", avion["source"]["duree"])
        self.assertIn("estimés", avion["source"]["duree"])
        for valeur in ("distance", "co2", "duree"):
            self.assertIn("paire de calcul", avion["source"][valeur])
        # Lien de vérification : tous les aéroports possibles des deux villes, et la date.
        self.assertEqual(avion["verification"]["nom"], "Google Flights")
        self.assertTrue(avion["verification"]["url"].startswith("https://www.google.com/travel/flights/search?tfs="))

    def test_l_avion_est_le_mode_le_plus_emetteur(self):
        # Avec la méthode homogène, l'avion ne passe plus sous la voiture.
        self.simuler_sources(fausses_sources)
        co2 = {option["mode"]: option["co2_kg"] for option in comparer("Paris", "Lyon", DATE, CLES)["options"]}
        self.assertEqual(max(co2, key=co2.get), "avion")
        self.assertEqual(sorted(co2, key=co2.get), ["train", "bus", "voiture", "avion"])

    def test_un_seul_appel_au_travel_impact_model(self):
        faux_appel = self.simuler_sources(fausses_sources)
        comparer("Paris", "Lyon", DATE, CLES)
        appels = [appel for appel in faux_appel.call_args_list if "travelimpactmodel" in appel.args[0]]
        self.assertEqual(len(appels), 1)

    def test_la_date_part_chez_transitous(self):
        faux_appel = self.simuler_sources(fausses_sources)
        comparer("Paris", "Lyon", DATE, CLES)
        adresses = [appel.args[0] for appel in faux_appel.call_args_list if "transitous" in appel.args[0]]
        # Train et car, le jour demandé (toute la journée, à partir de 0 h)…
        self.assertEqual(sum("time=2099-01-15T00" in adresse for adresse in adresses), 2)
        # … et, comme ce jour est au-delà de l'horizon de Transitous, à la date de référence.
        self.assertEqual(len(adresses), 4)

    def test_mode_sans_trajet_signale(self):
        def sans_train(url, corps=None, entetes=None):
            if "transitous" in url and "COACH" not in url:
                return {"itineraries": []}
            return fausses_sources(url, corps, entetes)

        self.simuler_sources(sans_train)
        # La grille SNCF contient Paris-Lyon : on la fait taire pour ce test (voir TestDisponibilites).
        with mock.patch.object(sncf, "liaison_connue", return_value=False):
            resultat = comparer("Paris", "Lyon", DATE, CLES)
        self.assertEqual([option["mode"] for option in resultat["options"]], ["avion", "bus", "voiture"])
        self.assertIn("train", resultat["sans_option"])

    def test_sources_en_panne_sauf_geocodage_repli_sur_les_baremes(self):
        def panne(url, corps=None, entetes=None):
            if "pelias" in url:
                return fausses_sources(url)
            raise commun.ErreurSource("panne simulée")

        self.simuler_sources(panne)
        resultat = comparer("Paris", "Lyon", DATE, CLES)
        self.assertEqual(len(resultat["options"]), 4)  # le site ne plante pas : il dégrade la précision
        self.assertIn("Barème", resultat["options"][3]["source"]["distance"])
        # L'avion ne dépend plus de sa source : calcul ADEME, simplement sans valeur indicative.
        self.assertIn("ADEME", resultat["options"][0]["source"]["co2"])
        self.assertIsNone(resultat["options"][0]["co2_indicatif"])

    def test_geocodage_en_panne(self):
        def panne(url, corps=None, entetes=None):
            raise commun.ErreurSource("panne simulée")

        self.simuler_sources(panne)
        with self.assertRaises(ErreurDemande) as contexte:
            comparer("Paris", "Lyon", DATE, CLES)
        self.assertEqual(contexte.exception.code, 503)  # service indisponible, pas « ville introuvable »
        self.assertIn("ne répond pas", str(contexte.exception))

    def test_demandes_refusees(self):
        self.simuler_sources(fausses_sources)
        cas = [
            (("Paris", "", DATE, CLES), 400),  # paramètre manquant
            (("Paris", "Lyon", "15/01/2099", CLES), 400),  # mauvais format de date
            (("Paris", "Lyon", "2020-01-01", CLES), 400),  # date passée
            (("Paris", "Paris", DATE, CLES), 400),  # même ville
            (("Paris", "Nullepart", DATE, CLES), 404),  # ville introuvable
            (("Paris", "Lyon", DATE, {}), 503),  # clé de géocodage absente
        ]
        for arguments, code in cas:
            with self.subTest(arguments=arguments[:3]):
                with self.assertRaises(ErreurDemande) as contexte:
                    comparer(*arguments)
                self.assertEqual(contexte.exception.code, code)


def sauf(morceau, erreur=None):
    """Sources simulées dont une est coupée : celle dont l'adresse contient « morceau »."""
    erreur = erreur or commun.ErreurSource("panne simulée")

    def sources(url, corps=None, entetes=None):
        if morceau in url:
            raise erreur
        return fausses_sources(url, corps, entetes)

    return sources


class TestRobustesse(TestAdaptateur):
    """Étape 13 : chaque source coupée à son tour, et les cas limites.

    Le site doit répondre quand même, et dire ce qu'il a dégradé.
    """

    def remarques_par_mode(self, resultat):
        return {option["mode"]: " ".join(option["remarques"]) for option in resultat["options"]}

    def test_itineraire_en_panne_seule_la_voiture_est_degradee(self):
        self.simuler_sources(sauf("directions"))
        resultat = comparer("Paris", "Lyon", DATE, CLES)
        remarques = self.remarques_par_mode(resultat)

        self.assertEqual(len(resultat["options"]), 4)
        self.assertIn("Précision dégradée : OpenRouteService ne répond pas", remarques["voiture"])
        self.assertIn("Barème", resultat["options"][3]["source"]["distance"])
        for mode in ("train", "bus"):
            self.assertNotIn("Précision dégradée", remarques[mode])

    def test_transitous_en_panne_train_et_car_degrades(self):
        self.simuler_sources(sauf("transitous"))
        resultat = comparer("Paris", "Lyon", DATE, CLES)
        remarques = self.remarques_par_mode(resultat)

        self.assertEqual(len(resultat["options"]), 4)
        self.assertIn("Précision dégradée : Transitous ne répond pas", remarques["train"])
        self.assertIn("l'existence d'un trajet en train n'est pas vérifiée", remarques["train"])
        self.assertIn("l'existence d'un trajet en car n'est pas vérifiée", remarques["bus"])
        self.assertNotIn("Précision dégradée", remarques["voiture"])
        # Le prix du train reste celui du fichier SNCF : il ne dépend pas de Transitous.
        self.assertIn("SNCF", resultat["options"][1]["source"]["prix"])

    def test_transitous_sans_contact_on_dit_pourquoi(self):
        self.simuler_sources(fausses_sources)
        resultat = comparer("Paris", "Lyon", DATE, {**CLES, "TRANSITOUS_CONTACT": ""})
        self.assertIn("contact manquant", self.remarques_par_mode(resultat)["train"])

    def test_travel_impact_model_en_panne_le_calcul_retenu_ne_change_pas(self):
        self.simuler_sources(fausses_sources)
        reference = comparer("Paris", "Lyon", DATE, CLES)["options"][0]
        commun.FICHIER_CACHE.unlink()  # on repart sans cache
        self.simuler_sources(sauf("travelimpactmodel"))
        avion = comparer("Paris", "Lyon", DATE, CLES)["options"][0]

        self.assertEqual(avion["co2_kg"], reference["co2_kg"])  # calcul ADEME : inchangé
        self.assertEqual(avion["niveau"], reference["niveau"])
        self.assertIsNone(avion["co2_indicatif"])
        self.assertIn("Travel Impact Model indisponible", " ".join(avion["remarques"]))

    def test_toutes_les_sources_coupees_apres_une_premiere_recherche(self):
        # Deuxième niveau du repli : le cache de la même requête, même ancien.
        self.simuler_sources(fausses_sources)
        premiere = comparer("Paris", "Lyon", DATE, CLES)
        self.vieillir_cache(jours=40)
        self.simuler_panne()
        seconde = comparer("Paris", "Lyon", DATE, CLES)

        self.assertEqual(len(seconde["options"]), 4)
        for avant, apres in zip(premiere["options"], seconde["options"]):
            with self.subTest(mode=avant["mode"]):
                self.assertEqual(apres["co2_kg"], avant["co2_kg"])
                self.assertEqual(apres["duree_min"], avant["duree_min"])
                self.assertNotIn("Précision dégradée", " ".join(apres["remarques"]))
        # La provenance dit que la valeur vient du cache, et de quand.
        self.assertIn("cache du", seconde["options"][3]["source"]["distance"])
        self.assertIn("cache du", seconde["options"][1]["source"]["duree"])
        self.assertIn("cache du", seconde["depart"]["source"])

    def test_quota_de_geocodage_depasse_message_clair(self):
        self.simuler_sources(sauf("pelias", commun.ErreurSource("HTTP 429", code=429)))
        code, reponse = serveur.repondre_a_comparer({"depart": "Paris", "arrivee": "Lyon", "date": DATE}, CLES)
        self.assertEqual(code, 503)
        self.assertIn("quota", reponse["erreur"])
        self.assertIn("Paris", reponse["erreur"])

    def test_quota_d_itineraires_depasse_le_site_repond_et_le_dit(self):
        self.simuler_sources(sauf("directions", commun.ErreurSource("HTTP 429", code=429)))
        resultat = comparer("Paris", "Lyon", DATE, CLES)
        self.assertEqual(len(resultat["options"]), 4)
        self.assertIn("quota", self.remarques_par_mode(resultat)["voiture"])

    def test_trajet_sans_route_ni_train_ni_car(self):
        # Une île ou un autre continent : les sources répondent « rien », ce n'est pas une panne.
        def ile(url, corps=None, entetes=None):
            if "directions" in url:
                raise commun.ErreurSource("HTTP 404", corps='{"error":{"code":2009}}', code=404)
            if "transitous" in url:
                return {"itineraries": []}
            return fausses_sources(url, corps, entetes)

        self.simuler_sources(ile)
        with mock.patch.object(sncf, "liaison_connue", return_value=False):
            resultat = comparer("Paris", "Lyon", DATE, CLES)
        self.assertEqual([option["mode"] for option in resultat["options"]], ["avion"])
        self.assertEqual(sorted(resultat["sans_option"]), ["bus", "train", "voiture"])
        self.assertTrue(all(resultat["sans_option"].values()))  # chaque absence a sa raison

    def test_aucun_mode_disponible_la_reponse_reste_lisible(self):
        # Deux villes sans aéroport proche, sans route ni transport : aucune option, pas d'erreur.
        def rien(url, corps=None, entetes=None):
            if "directions" in url:
                raise commun.ErreurSource("HTTP 404", corps='{"error":{"code":2009}}', code=404)
            return {"itineraries": []}

        self.simuler_sources(rien)
        demande = {"depart": "Ici", "depart_point": "-30.0,40.0", "arrivee": "Là", "arrivee_point": "-35.0,45.0", "date": DATE}
        code, reponse = serveur.repondre_a_comparer(demande, CLES)
        self.assertEqual(code, 200)
        self.assertEqual(reponse["segments"][0]["options"], [])
        self.assertEqual(len(reponse["segments"][0]["sans_option"]), 4)
        self.assertIsNone(reponse["raccourcis"])
        json.dumps(reponse)

    def test_erreur_imprevue_dans_un_mode_les_autres_restent(self):
        self.simuler_sources(fausses_sources)
        with mock.patch("backend.adaptateurs.ors.option_voiture", side_effect=RuntimeError("bogue simulé")), \
                mock.patch("traceback.print_exc"):
            resultat = comparer("Paris", "Lyon", DATE, CLES)
        self.assertEqual([option["mode"] for option in resultat["options"]], ["avion", "train", "bus"])
        self.assertIn("erreur interne", resultat["sans_option"]["voiture"])

    def test_voyage_a_etapes_une_source_coupee(self):
        self.simuler_sources(sauf("transitous"))
        demande = {"depart": "Paris", "etape1": "Brest, Finistère, France", "etape1_point": POINT_BREST_FRANCE,
                   "arrivee": "Lyon", "date": DATE}
        code, reponse = serveur.repondre_a_comparer(demande, CLES)
        self.assertEqual(code, 200)
        self.assertEqual(len(reponse["segments"]), 2)
        self.assertIsNotNone(reponse["raccourcis"])  # les totaux se calculent quand même


class TestHomonymes(TestAdaptateur):
    def test_plusieurs_villes_on_demande_au_lieu_de_choisir(self):
        faux_appel = self.simuler_sources(fausses_sources)
        resultat = comparer("Brest", "Lyon", DATE, CLES)

        self.assertNotIn("options", resultat)  # rien n'est comparé tant que le lieu n'est pas choisi
        self.assertEqual(list(resultat["a_preciser"]), ["depart"])  # Lyon, lui, est sans ambiguïté
        self.assertEqual(
            [lieu["nom"] for lieu in resultat["a_preciser"]["depart"]],
            ["Brest, Biélorussie", "Brest, Finistère, France"],
        )
        # Aucun quota dépensé en itinéraires ou en horaires avant le choix.
        self.assertTrue(all("pelias" in appel.args[0] for appel in faux_appel.call_args_list))
        json.dumps(resultat)

    def test_ville_choisie_dans_une_liste(self):
        # Le site renvoie le nom complet de la ville choisie et sa position.
        faux_appel = self.simuler_sources(fausses_sources)
        resultat = comparer("Brest, Finistère, France", "Lyon", DATE, CLES, point_depart=POINT_BREST_FRANCE)

        self.assertEqual(resultat["depart"]["nom"], "Brest, Finistère, France")
        self.assertEqual(resultat["depart"]["ville"], "Brest")
        self.assertAlmostEqual(resultat["depart"]["lon"], -4.4861)
        self.assertAlmostEqual(resultat["depart"]["lat"], 48.3904)
        self.assertTrue(resultat["options"])
        # Brest n'est plus cherché par son nom : un seul géocodage, celui de Lyon.
        geocodages = [appel.args[0] for appel in faux_appel.call_args_list if "pelias" in appel.args[0]]
        self.assertEqual(len(geocodages), 1)
        self.assertIn("text=Lyon", geocodages[0])

    def test_position_illisible_on_cherche_par_le_nom(self):
        # Un lien abîmé ne doit pas faire planter : la position est ignorée, la question reposée.
        self.simuler_sources(fausses_sources)
        for point in ("n'importe quoi", "12", "500,48", "-4.48,95", ""):
            with self.subTest(point=point):
                resultat = comparer("Brest", "Lyon", DATE, CLES, point_depart=point)
                self.assertIn("depart", resultat["a_preciser"])

    def test_les_deux_villes_a_preciser(self):
        self.simuler_sources(fausses_sources)
        resultat = comparer("Brest", "Brest", DATE, CLES)
        self.assertEqual(sorted(resultat["a_preciser"]), ["arrivee", "depart"])

    def test_la_route_transmet_le_choix(self):
        self.simuler_sources(fausses_sources)
        demande = {"depart": "Brest", "arrivee": "Lyon", "date": DATE}
        code, reponse = serveur.repondre_a_comparer(demande, CLES)
        self.assertEqual(code, 200)
        self.assertIn("a_preciser", reponse)

        demande = {**demande, "depart": "Brest, Finistère, France", "depart_point": POINT_BREST_FRANCE}
        code, reponse = serveur.repondre_a_comparer(demande, CLES)
        self.assertEqual(code, 200)
        self.assertEqual(reponse["etapes"][0]["nom"], "Brest, Finistère, France")
        self.assertEqual(len(reponse["segments"][0]["options"]), 4)


class TestRouteLieux(TestAdaptateur):
    REPONSE = {"features": [ville_geocodee("x", "Brest", "Finistère", "France", [-4.4861, 48.3904])]}

    def test_propositions(self):
        self.simuler_reponse(self.REPONSE)
        code, reponse = serveur.repondre_a_lieux({"texte": "Bres"}, CLES)
        self.assertEqual(code, 200)
        self.assertEqual([lieu["nom"] for lieu in reponse["lieux"]], ["Brest, Finistère, France"])
        json.dumps(reponse)

    def test_moins_de_trois_lettres_la_source_n_est_pas_interrogee(self):
        faux_appel = self.simuler_reponse(self.REPONSE)
        for texte in ("", "B", "Br", "  Br  "):
            with self.subTest(texte=texte):
                self.assertEqual(serveur.repondre_a_lieux({"texte": texte}, CLES), (200, {"lieux": []}))
        faux_appel.assert_not_called()  # le quota de géocodage est préservé

    def test_panne_liste_vide_et_signalee(self):
        # La page affiche alors : « propositions indisponibles, tapez le nom en entier ».
        self.simuler_panne()
        self.assertEqual(serveur.repondre_a_lieux({"texte": "Bres"}, CLES), (200, {"lieux": [], "indisponible": True}))

    def test_aucune_ville_ne_correspond_ce_n_est_pas_une_panne(self):
        self.simuler_reponse({"features": []})
        self.assertEqual(serveur.repondre_a_lieux({"texte": "Xyzzy"}, CLES), (200, {"lieux": []}))


class TestRoute(TestAdaptateur):
    def test_reponse_correcte(self):
        self.simuler_sources(fausses_sources)
        code, reponse = serveur.repondre_a_comparer({"depart": "Paris", "arrivee": "Lyon", "date": DATE}, CLES)
        self.assertEqual(code, 200)
        # La route répond toujours par segments ; un trajet simple en a un seul.
        self.assertEqual(len(reponse["segments"]), 1)
        self.assertEqual(len(reponse["segments"][0]["options"]), 4)

    def test_parametre_manquant(self):
        code, reponse = serveur.repondre_a_comparer({"depart": "Paris"}, CLES)
        self.assertEqual(code, 400)
        self.assertIn("erreur", reponse)


AJACCIO = [8.735367, 41.926997]
BANGKOK = [100.644533, 13.881591]
GAP = [6.044383, 44.518465]


class TestAeroports(unittest.TestCase):
    def test_paris(self):
        # Les trois plus proches, du plus près au plus loin.
        self.assertEqual([aeroport["iata"] for aeroport in aeroports.aeroports_proches(PARIS)], ["ORY", "CDG", "BVA"])

    def test_plein_ocean(self):
        self.assertEqual(aeroports.aeroports_proches([-30.0, 40.0]), [])

    def test_ajaccio_retient_son_aeroport_meme_s_il_est_moyen(self):
        proches = aeroports.aeroports_proches(AJACCIO)
        self.assertEqual(proches[0]["iata"], "AJA")
        self.assertFalse(proches[0]["grand"])
        self.assertLess(proches[0]["eloignement_km"], 10)

    def test_grands_seulement(self):
        self.assertTrue(all(aeroport["grand"] for aeroport in aeroports.aeroports_proches(AJACCIO, grands_seulement=True)))
        self.assertNotIn("AJA", [aeroport["iata"] for aeroport in aeroports.aeroports_proches(AJACCIO, grands_seulement=True)])


MARSEILLE_VILLE = [5.369780, 43.296482]
BRUXELLES = [4.351697, 50.846557]


class TestChoixDesAeroports(TestAdaptateur):
    """Avion de ville à ville : aéroports possibles, paire de calcul, et quand l'avion n'est pas proposé."""

    def setUp(self):
        super().setUp()
        VOLS_INCONNUS.clear()
        self.addCleanup(VOLS_INCONNUS.clear)

    def avion(self, a, b, sources=fausses_sources):
        self.faux_appel = self.simuler_sources(sources)
        return _option_avion(a, b, CLES, "2026-12-16")

    def codes(self, option, cote):
        return [aeroport["iata"] for aeroport in option.aeroports[cote]]

    def test_aeroports_possibles_et_paire_de_calcul(self):
        option, raison = self.avion(PARIS, LYON)
        self.assertIsNone(raison)
        self.assertEqual(self.codes(option, "depart"), ["ORY", "CDG", "BVA"])
        self.assertEqual(self.codes(option, "arrivee"), ["LYS", "GNB", "CMF", "NCY"])
        # Paire de calcul : la plus longue piste parmi les aéroports proches, pas forcément le plus proche.
        self.assertEqual(option.aeroports["paire_de_calcul"], ["CDG", "LYS"])
        self.assertEqual([a["iata"] for a in option.aeroports["depart"] if a["de_calcul"]], ["CDG"])

    def test_aeroport_principal_la_plus_longue_piste_parmi_les_plus_proches(self):
        premier = lambda point: aeroports.classer_par_importance(aeroports.aeroports_proches(point))[0]["iata"]  # noqa: E731
        self.assertEqual(premier(PARIS), "CDG")  # Orly est plus près, Roissy a la plus longue piste
        self.assertEqual(premier([-73.9708, 40.68295]), "JFK")  # New York : pas LaGuardia
        self.assertEqual(premier([-0.1276, 51.5072]), "LHR")  # Londres : pas London City
        # Ajaccio : Figari a une piste plus longue, mais il est à 56 km, contre 6 km.
        self.assertEqual(premier(AJACCIO), "AJA")
        self.assertEqual(aeroports.classer_par_importance([]), [])

    def test_un_seul_appel_au_travel_impact_model_pour_toutes_les_paires(self):
        self.avion(PARIS, LYON)
        appels = [appel for appel in self.faux_appel.call_args_list if "travelimpactmodel" in appel.args[0]]
        self.assertEqual(len(appels), 1)
        self.assertEqual(len(appels[0].kwargs["corps"]["markets"]), 12)  # 3 aéroports à Paris × 4 à Lyon

    def test_un_aeroport_sans_aucune_estimation_n_est_pas_possible(self):
        VOLS_INCONNUS.update(("CDG", arrivee["iata"]) for arrivee in aeroports.aeroports_proches(LYON))
        option, _ = self.avion(PARIS, LYON)
        self.assertEqual(self.codes(option, "depart"), ["ORY", "BVA"])
        self.assertEqual(option.aeroports["paire_de_calcul"], ["ORY", "LYS"])

    def test_la_paire_de_calcul_est_toujours_une_paire_estimee(self):
        # Roissy reste possible (il a une estimation vers Grenoble), mais pas avec Lyon.
        VOLS_INCONNUS.add(("CDG", "LYS"))
        option, _ = self.avion(PARIS, LYON)
        self.assertIn("CDG", self.codes(option, "depart"))
        self.assertNotEqual(option.aeroports["paire_de_calcul"], ["CDG", "LYS"])
        self.assertNotIn(tuple(option.aeroports["paire_de_calcul"]), VOLS_INCONNUS)

    def test_aucune_estimation_l_avion_reste_propose_avec_une_remarque(self):
        # Cas réel du 2026-12-09 : rien pour Paris-Brest, alors qu'un vol direct Roissy-Brest existe.
        VOLS_INCONNUS.add("TOUS")
        option, raison = self.avion(PARIS, LYON)
        self.assertIsNone(raison)
        self.assertTrue(option.remarques[0].startswith("Aucune estimation du Travel Impact Model : vol à vérifier"))
        self.assertFalse(any("Vol direct non vérifié" in remarque for remarque in option.remarques))
        self.assertIsNone(option.co2_indicatif)  # pas de valeur indicative
        # Tous les aéroports proches restent listés, et le lien de vérification est là.
        self.assertEqual(self.codes(option, "depart"), ["ORY", "CDG", "BVA"])
        self.assertEqual(option.aeroports["paire_de_calcul"], ["CDG", "LYS"])
        self.assertIn("google.com/travel/flights", option.verification["url"])
        # Le calcul retenu (ADEME) ne dépend pas de cette source.
        self.assertEqual(option.niveau, "E")

    def test_aucune_estimation_et_que_des_aeroports_moyens_pas_d_avion(self):
        VOLS_INCONNUS.add("TOUS")
        vrais = aeroports.aeroports_proches
        tous_moyens = lambda point, grands_seulement=False: [{**a, "grand": False} for a in vrais(point)]  # noqa: E731
        with mock.patch.object(aeroports, "aeroports_proches", tous_moyens):
            option, raison = self.avion(PARIS, LYON)
        self.assertIsNone(option)
        self.assertIn("tous de taille moyenne", raison)
        self.assertIn("aucune estimation", raison)
        self.assertIn("ORY, CDG, BVA", raison)

    def test_que_des_aeroports_moyens_mais_une_estimation_l_avion_est_propose(self):
        vrais = aeroports.aeroports_proches
        tous_moyens = lambda point, grands_seulement=False: [{**a, "grand": False} for a in vrais(point)]  # noqa: E731
        with mock.patch.object(aeroports, "aeroports_proches", tous_moyens):
            option, _ = self.avion(PARIS, LYON)
        self.assertIn("Peu de lignes depuis cet aéroport", option.remarques[0])

    def test_pas_d_aeroport(self):
        option, raison = self.avion(PARIS, GAP)
        self.assertIsNone(option)
        self.assertEqual(raison, "Pas d'aéroport à moins de 100 km d'une des deux villes.")
        self.faux_appel.assert_not_called()

    def test_pas_d_avion_en_dessous_de_300_km(self):
        option, raison = self.avion(PARIS, BRUXELLES)
        self.assertIsNone(option)
        self.assertIn("264 km à vol d'oiseau", raison)
        self.assertIn("en dessous de 300 km", raison)
        self.faux_appel.assert_not_called()

    def test_long_vol_seulement_les_grands_aeroports(self):
        option, _ = self.avion(AJACCIO, BANGKOK)
        self.assertTrue(all(a["type"] == "grand" for cote in ("depart", "arrivee") for a in option.aeroports[cote]))
        self.assertIn("Vol direct non vérifié", option.remarques[0])

    def test_peu_de_lignes_seulement_si_tous_les_aeroports_d_un_cote_sont_moyens(self):
        # Ajaccio : AJA (moyen) et Figari (grand). Tant qu'un grand aéroport est possible, pas de remarque.
        option, _ = self.avion(MARSEILLE_VILLE, AJACCIO)
        self.assertEqual(self.codes(option, "arrivee")[:2], ["AJA", "FSC"])
        self.assertIn("grand", [aeroport["type"] for aeroport in option.aeroports["arrivee"]])
        self.assertIn("Vol direct non vérifié", option.remarques[0])

    def test_peu_de_lignes_quand_il_ne_reste_que_des_aeroports_moyens(self):
        # Sans estimation pour les grands aéroports de Corse, il ne reste que des moyens à l'arrivée.
        VOLS_INCONNUS.update(
            (depart["iata"], arrivee["iata"])
            for depart in aeroports.aeroports_proches(MARSEILLE_VILLE)
            for arrivee in aeroports.aeroports_proches(AJACCIO) if arrivee["grand"]
        )
        option, _ = self.avion(MARSEILLE_VILLE, AJACCIO)
        self.assertEqual(self.codes(option, "arrivee")[0], "AJA")
        self.assertTrue(all(aeroport["type"] == "moyen" for aeroport in option.aeroports["arrivee"]))
        self.assertIn("Peu de lignes depuis cet aéroport : vol à vérifier", option.remarques[0])
        self.assertFalse(any("Vol direct non vérifié" in remarque for remarque in option.remarques))

    def test_lien_de_ville_a_ville(self):
        option, _ = self.avion(PARIS, LYON)
        from backend.adaptateurs import tim
        self.assertEqual(option.verification["url"], tim.lien_google_flights(["ORY", "CDG", "BVA"], ["LYS", "GNB", "CMF", "NCY"], "2026-12-16"))

    def test_travel_impact_model_en_panne_tous_les_aeroports_restent_possibles(self):
        # Sans réponse, on ne sait pas quels aéroports écarter : on ne retire pas l'avion pour autant.
        option, _ = self.avion(PARIS, LYON, sauf("travelimpactmodel"))
        self.assertEqual(self.codes(option, "depart"), ["ORY", "CDG", "BVA"])
        self.assertEqual(option.aeroports["paire_de_calcul"], ["CDG", "LYS"])
        self.assertIn("Travel Impact Model indisponible", " ".join(option.remarques))

    def test_openrouteservice_en_panne_forfait_pour_l_acces(self):
        option, _ = self.avion(PARIS, LYON, sauf("directions"))
        roissy = next(a for a in option.aeroports["depart"] if a["de_calcul"])
        self.assertIsNone(roissy["acces_min"])
        self.assertIn("Forfait", roissy["acces_source"])
        self.assertAlmostEqual(option.duree_min, commun.estimer_duree_avion_min(option.distance_km))
        self.assertIn("forfait", option.source["duree"])

    def test_acces_demande_une_fois_par_couple_ville_aeroport(self):
        self.avion(PARIS, LYON)
        acces = [appel for appel in self.faux_appel.call_args_list if "directions" in appel.args[0]]
        self.assertEqual(len(acces), 2)  # Paris-Roissy et Saint-Exupéry-Lyon
        # L'aéroport est cherché jusqu'à 2 000 m d'une route : sa position est souvent au milieu des pistes.
        self.assertEqual(acces[0].kwargs["corps"]["radiuses"], [350, 2000])
        self.assertEqual(acces[1].kwargs["corps"]["radiuses"], [2000, 350])
        _option_avion(PARIS, LYON, CLES, "2026-12-20")  # autre date, mêmes aéroports : tout vient du cache
        self.assertEqual(len([appel for appel in self.faux_appel.call_args_list if "directions" in appel.args[0]]), 2)


class TestDisponibilites(TestAdaptateur):
    """Train et car : aucun trajet, horaires pas encore publiés, source en panne, second avis de la grille SNCF."""

    PROCHE = (transitous.aujourdhui() + timedelta(days=7)).isoformat()

    def sources_sans_train(self, sauf_le=None):
        """Transitous ne trouve aucun train, sauf le jour « sauf_le » ; le car, lui, existe toujours."""

        def sources(url, corps=None, entetes=None):
            if "transitous" in url and "COACH" not in url and (sauf_le is None or f"time={sauf_le}" not in url):
                return {"itineraries": []}
            return fausses_sources(url, corps, entetes)

        return self.simuler_sources(sources)

    def test_aucun_trajet_ce_jour_la(self):
        self.sources_sans_train()
        with mock.patch.object(sncf, "liaison_connue", return_value=False):
            resultat = comparer("Paris", "Lyon", self.PROCHE, CLES)
        self.assertEqual(resultat["sans_option"]["train"], "Aucun trajet en train trouvé par Transitous ce jour-là.")

    def test_horaires_pas_encore_publies_on_regarde_le_meme_jour_de_la_semaine(self):
        reference = transitous.date_de_reference(DATE)
        faux_appel = self.sources_sans_train(sauf_le=reference)
        resultat = comparer("Paris", "Lyon", DATE, CLES)

        train = next(option for option in resultat["options"] if option["mode"] == "train")
        self.assertAlmostEqual(train["duree_min"], 140.0)
        self.assertNotIn("train", resultat["sans_option"])  # on ne dit plus « aucun trajet »
        remarque = " ".join(train["remarques"])
        self.assertIn("Horaires pas encore publiés pour le 15 janvier 2099.", remarque)
        self.assertIn(f"Durée relevée le {transitous.ecrire_jour(reference)}, même jour de la semaine.", remarque)
        self.assertIn(reference, train["source"]["duree"])
        self.assertEqual(train["trajet"]["date_des_horaires"], reference)
        # Quatre appels à Transitous : train et car, le jour demandé et à la date de référence.
        self.assertEqual(sum("transitous" in appel.args[0] for appel in faux_appel.call_args_list), 4)

    def test_horaires_pas_publies_et_rien_a_la_date_de_reference(self):
        self.sources_sans_train()
        with mock.patch.object(sncf, "liaison_connue", return_value=False):
            resultat = comparer("Paris", "Lyon", DATE, CLES)
        raison = resultat["sans_option"]["train"]
        self.assertIn("Horaires pas encore publiés pour le 15 janvier 2099", raison)
        self.assertIn("même jour de la semaine", raison)

    def test_second_avis_la_grille_sncf_connait_la_liaison(self):
        # Transitous ne trouve rien, même après relance, mais Paris-Lyon est dans tarifs_sncf.csv.
        self.sources_sans_train()
        resultat = comparer("Paris", "Lyon", DATE, CLES)

        train = next(option for option in resultat["options"] if option["mode"] == "train")
        self.assertIn("Liaison existante selon la grille SNCF, horaires non trouvés", " ".join(train["remarques"]))
        self.assertIn("Barème", train["source"]["duree"])
        self.assertIn("SNCF", train["source"]["prix"])
        self.assertIsNone(train["trajet"])
        self.assertNotIn("train", resultat["sans_option"])

    def test_pas_de_second_avis_pour_le_car_ni_hors_de_la_grille(self):
        def rien(url, corps=None, entetes=None):
            if "transitous" in url:
                return {"itineraries": []}
            return fausses_sources(url, corps, entetes)

        self.simuler_sources(rien)
        resultat = comparer("Paris", "Brest", self.PROCHE, CLES, point_arrivee="23.6884,52.0976")  # Brest, Biélorussie
        self.assertEqual(sorted(mode for mode in ("train", "bus") if mode in resultat["sans_option"]), ["bus", "train"])

    def test_source_en_panne_ce_n_est_ni_aucun_trajet_ni_la_grille(self):
        self.simuler_sources(sauf("transitous"))
        resultat = comparer("Paris", "Lyon", DATE, CLES)
        train = next(option for option in resultat["options"] if option["mode"] == "train")
        remarque = " ".join(train["remarques"])
        self.assertIn("Précision dégradée : Transitous", remarque)
        self.assertNotIn("grille SNCF", remarque)


if __name__ == "__main__":
    unittest.main()
