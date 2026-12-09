"""Tests de l'adaptateur Transitous, avec des réponses simulées."""

import unittest
from datetime import date
from unittest import mock

from backend.adaptateurs import transitous
from backend.tests.outils import LYON, PARIS, TestAdaptateur


def itineraire(duree_s, modes):
    """Fabrique un itinéraire réduit aux champs lus par l'adaptateur."""
    return {"duration": duree_s, "legs": [{"mode": mode} for mode in modes]}


# Forme d'une vraie réponse Paris-Lyon (relevé du 2026-11-12), réduite à l'essentiel.
REPONSE_TRAIN = {
    "itineraries": [
        itineraire(9000, ["WALK", "SUBWAY", "HIGHSPEED_RAIL", "BUS", "WALK"]),
        itineraire(8400, ["WALK", "SUBWAY", "HIGHSPEED_RAIL", "SUBWAY", "WALK"]),  # le plus rapide : 140 min
        itineraire(3000, ["WALK", "BUS", "WALK"]),  # sans train : à ignorer
    ]
}
REPONSE_BUS = {
    "itineraries": [
        itineraire(23280, ["WALK", "SUBWAY", "COACH", "SUBWAY", "WALK"]),  # 388 min
        itineraire(24180, ["WALK", "SUBWAY", "COACH", "WALK"]),
    ]
}


class TestTransitous(TestAdaptateur):
    def test_train_garde_le_trajet_le_plus_rapide(self):
        self.simuler_reponse(REPONSE_TRAIN)
        option = transitous.option_train(PARIS, LYON, "contact@exemple.fr")

        self.assertEqual(option.mode, "train")
        self.assertAlmostEqual(option.duree_min, 140.0)  # secondes converties en minutes
        self.assertEqual(option.source["duree"], "Transitous")
        # La distance ne vient pas de Transitous : elle est estimée, et c'est dit.
        self.assertGreater(option.distance_km, 392)
        self.assertIn("Barème", option.source["distance"])
        self.assertEqual(option.niveau, "A")

    def test_bus(self):
        self.simuler_reponse(REPONSE_BUS)
        option = transitous.option_bus(PARIS, LYON, "contact@exemple.fr")

        self.assertEqual(option.mode, "bus")
        self.assertAlmostEqual(option.duree_min, 388.0)
        self.assertEqual(option.niveau, "B")

    def test_requete_envoyee(self):
        faux_appel = self.simuler_reponse(REPONSE_TRAIN)
        transitous.option_train(PARIS, LYON, "contact@exemple.fr")

        url = faux_appel.call_args.args[0]
        # Transitous attend « latitude,longitude » (la virgule devient %2C dans une URL).
        self.assertIn("fromPlace=48.8566%2C2.3522", url)
        self.assertIn("toPlace=45.764%2C4.8357", url)
        # Toute la journée (24 heures à partir de 0 h), et 45 minutes pour rejoindre la gare.
        self.assertIn("T00%3A00%3A00Z", url)
        self.assertIn("searchWindow=86400", url)
        self.assertIn("maxPreTransitTime=2700", url)
        self.assertIn("maxPostTransitTime=2700", url)
        # Le métro et le RER sont autorisés pour rejoindre la gare.
        self.assertIn("transitModes=RAIL%2CSUBWAY%2CSUBURBAN%2CTRAM%2CBUS", url)
        # Le contact part dans l'en-tête User-Agent, comme Transitous le demande.
        self.assertIn("contact@exemple.fr", faux_appel.call_args.kwargs["entetes"]["User-Agent"])

    def test_aucun_itineraire_pas_d_option(self):
        self.simuler_reponse({"itineraries": []})
        self.assertIsNone(transitous.option_train(PARIS, LYON, "contact@exemple.fr"))

    def test_deuxieme_demande_servie_par_le_cache(self):
        faux_appel = self.simuler_reponse(REPONSE_TRAIN)
        transitous.option_train(PARIS, LYON, "contact@exemple.fr")
        option = transitous.option_train(PARIS, LYON, "contact@exemple.fr")

        self.assertEqual(faux_appel.call_count, 1)
        self.assertAlmostEqual(option.duree_min, 140.0)
        self.assertIn("cache du", option.source["duree"])

    def test_panne_sans_cache_repli_sur_le_bareme(self):
        self.simuler_panne()
        option = transitous.option_bus(PARIS, LYON, "contact@exemple.fr")

        self.assertGreater(option.duree_min, 0)
        self.assertIn("Barème", option.source["duree"])
        self.assertIn("indisponible", option.source["duree"])

    def test_sans_contact_la_source_n_est_pas_interrogee(self):
        faux_appel = self.simuler_reponse(REPONSE_TRAIN)
        option = transitous.option_train(PARIS, LYON, None)

        faux_appel.assert_not_called()
        self.assertIn("Barème", option.source["duree"])


def etape(mode, minutes, de=None, a=None, heure=None):
    """Une étape d'itinéraire, avec les champs d'une vraie réponse que l'adaptateur lit."""
    return {"mode": mode, "duration": minutes * 60, "from": {"name": de}, "to": {"name": a}, "startTime": heure}


# Calais-Douvres par Londres (relevé du 2026-12-09, durées en minutes) : trois trains, quatre gares.
PAR_LONDRES = {"duration": 275 * 60, "legs": [
    etape("WALK", 6), etape("BUS", 5),
    etape("REGIONAL_RAIL", 37, "Calais Ville", "Lille Europe", "2026-12-16T05:57:00Z"),
    etape("HIGHSPEED_RAIL", 82, "Lille-Europe", "St-Pancras-International"),
    etape("REGIONAL_RAIL", 66, "London St Pancras International", "Dover Priory"),
    etape("WALK", 8),
]}
# Un long trajet en bus de ville avec un petit bout de train : ce n'est pas « un train ».
SURTOUT_EN_BUS = {"duration": 100 * 60, "legs": [
    etape("BUS", 70), etape("REGIONAL_RAIL", 10, "Gare A", "Gare B"), etape("WALK", 5),
]}


class TestTrajetRetenu(TestAdaptateur):
    def test_gares_correspondances_et_heure_sont_gardees(self):
        self.simuler_reponse({"itineraries": [PAR_LONDRES]})
        option = transitous.option_train(PARIS, LYON, "contact@exemple.fr", "2026-12-16")

        self.assertAlmostEqual(option.duree_min, 275.0)
        self.assertEqual(option.trajet["depart"], "Calais Ville")
        self.assertEqual(option.trajet["arrivee"], "Dover Priory")
        self.assertEqual(option.trajet["correspondances"], 2)  # trois trains : deux changements
        self.assertEqual(option.trajet["heure_depart"], "2026-12-16T05:57:00Z")
        self.assertEqual(option.trajet["arret"], "gare")
        self.assertAlmostEqual(option.trajet["autres_transports_min"], 5.0)  # le bus pour rejoindre la gare

    def test_un_trajet_surtout_en_bus_n_est_pas_un_train(self):
        self.simuler_reponse({"itineraries": [SURTOUT_EN_BUS]})
        with mock.patch.object(transitous, "aujourdhui", return_value=date(2026, 12, 9)):
            recherche = transitous.chercher("train", PARIS, LYON, "contact@exemple.fr", "2026-12-16")
        self.assertIsNone(recherche.option)
        self.assertEqual(recherche.situation, transitous.AUCUN_TRAJET)

    def test_le_plus_rapide_parmi_les_vrais_trains(self):
        # Le trajet surtout en bus est plus court, mais c'est le train qui est retenu.
        self.simuler_reponse({"itineraries": [SURTOUT_EN_BUS, PAR_LONDRES]})
        option = transitous.option_train(PARIS, LYON, "contact@exemple.fr", "2026-12-16")
        self.assertAlmostEqual(option.duree_min, 275.0)

    def test_cache_d_avant_le_chantier_sans_detail(self):
        # Une réponse réduite à la durée (anciens tests, anciennes sources) reste lisible.
        self.simuler_reponse(REPONSE_TRAIN)
        option = transitous.option_train(PARIS, LYON, "contact@exemple.fr")
        self.assertIsNone(option.trajet["depart"])
        self.assertEqual(option.trajet["correspondances"], 0)


class TestHorizon(TestAdaptateur):
    """Au-delà de l'horizon (28 jours), Transitous ne connaît pas encore les horaires."""

    AUJOURDHUI = date(2026, 12, 9)  # un mercredi

    def setUp(self):
        super().setUp()
        remplacement = mock.patch.object(transitous, "aujourdhui", return_value=self.AUJOURDHUI)
        remplacement.start()
        self.addCleanup(remplacement.stop)
        # Horizon et marge figés pour ces tests : le réglage réel change quand l'horizon mesuré change.
        reglages = dict(transitous.charger_reglages(), horizon_jours=28, marge_jours=3)
        fige = mock.patch.object(transitous, "charger_reglages", return_value=reglages)
        fige.start()
        self.addCleanup(fige.stop)

    def test_la_date_de_reference_evite_les_jours_feries(self):
        # Vendredi 8 janvier 2027 : le 1er janvier puis le 25 décembre sont fériés, on recule au 18 décembre.
        self.assertEqual(transitous.date_de_reference("2027-01-08"), "2026-12-18")
        # Sans liste de jours fériés, on garde la date la plus lointaine.
        reglages = dict(transitous.charger_reglages(), jours_feries=[])
        self.assertEqual(transitous.date_de_reference("2027-01-08", reglages), "2027-01-01")
        # Si toutes les dates à venir sont fériées, on garde la première plutôt que rien.
        reglages["jours_feries"] = ["2027-01-01", "2026-12-25", "2026-12-18", "2026-12-11"]
        self.assertEqual(transitous.date_de_reference("2027-01-08", reglages), "2027-01-01")

    def test_date_de_reference(self):
        # Horizon 28 jours, marge 3 : on ne regarde pas plus loin que le 3 janvier 2027.
        self.assertIsNone(transitous.date_de_reference("2026-12-16"))  # J+7 : dans l'horizon
        self.assertIsNone(transitous.date_de_reference("2027-01-06"))  # J+28 : encore dedans
        self.assertEqual(transitous.date_de_reference("2027-01-07"), "2026-12-31")  # jeudi -> jeudi
        self.assertEqual(transitous.date_de_reference("2027-01-15"), "2026-12-18")  # vendredi -> vendredi
        self.assertEqual(transitous.date_de_reference("2027-01-23"), "2027-01-02")  # J+45, samedi
        self.assertEqual(transitous.date_de_reference("2027-06-07"), "2026-12-28")  # J+180, lundi
        for jour in ("2027-01-07", "2027-01-23", "2027-06-07", "2099-01-15"):
            reference = date.fromisoformat(transitous.date_de_reference(jour))
            self.assertEqual(reference.weekday(), date.fromisoformat(jour).weekday())
            self.assertLessEqual((reference - self.AUJOURDHUI).days, 25)
            self.assertGreater((reference - self.AUJOURDHUI).days, 18)

    def sans_horaires_apres_l_horizon(self, url, corps=None, entetes=None):
        return REPONSE_TRAIN if "time=2026-12-18" in url else {"itineraries": []}

    def test_relance_sur_le_meme_jour_de_la_semaine(self):
        faux_appel = self.simuler_sources(self.sans_horaires_apres_l_horizon)
        recherche = transitous.chercher("train", PARIS, LYON, "contact@exemple.fr", "2027-01-08")

        self.assertEqual(recherche.situation, transitous.HORAIRES_NON_PUBLIES)
        self.assertAlmostEqual(recherche.option.duree_min, 140.0)
        self.assertEqual(
            recherche.option.remarques,
            ["Horaires pas encore publiés pour le 8 janvier 2027. Durée relevée le 18 décembre 2026, même jour de la semaine."],
        )
        self.assertEqual(faux_appel.call_count, 2)
        # Dans la foulée, les deux réponses viennent du cache.
        transitous.chercher("train", PARIS, LYON, "contact@exemple.fr", "2027-01-08")
        self.assertEqual(faux_appel.call_count, 2)

    def test_pas_de_relance_dans_l_horizon(self):
        faux_appel = self.simuler_reponse({"itineraries": []})
        recherche = transitous.chercher("train", PARIS, LYON, "contact@exemple.fr", "2026-12-16")
        self.assertEqual(recherche.situation, transitous.AUCUN_TRAJET)
        self.assertEqual(recherche.message, "Aucun trajet en train trouvé par Transitous ce jour-là.")
        self.assertEqual(faux_appel.call_count, 1)

    def test_rien_non_plus_a_la_date_de_reference(self):
        self.simuler_reponse({"itineraries": []})
        recherche = transitous.chercher("bus", PARIS, LYON, "contact@exemple.fr", "2027-01-08")
        self.assertIsNone(recherche.option)
        self.assertEqual(recherche.situation, transitous.HORAIRES_NON_PUBLIES)
        self.assertEqual(
            recherche.message,
            "Horaires pas encore publiés pour le 8 janvier 2027, et aucun trajet en car trouvé par Transitous "
            "le 18 décembre 2026 (même jour de la semaine).",
        )

    def test_panne_pendant_la_relance(self):
        def sources(url, corps=None, entetes=None):
            if "time=2026-12-18" in url:
                raise transitous.commun.ErreurSource("panne simulée")
            return {"itineraries": []}

        self.simuler_sources(sources)
        recherche = transitous.chercher("train", PARIS, LYON, "contact@exemple.fr", "2027-01-08")
        self.assertEqual(recherche.situation, transitous.PANNE)
        self.assertIn("Précision dégradée", recherche.option.remarques[0])

    def test_horaires_publies_au_dela_de_l_horizon_prevu(self):
        # Transitous répond aussi bien pour la date lointaine que pour la date de référence :
        # ses horaires sont publiés, on garde sa réponse telle quelle, sans remarque.
        faux_appel = self.simuler_reponse(REPONSE_TRAIN)
        recherche = transitous.chercher("train", PARIS, LYON, "contact@exemple.fr", "2027-03-01")
        self.assertEqual(recherche.situation, transitous.TROUVE)
        self.assertEqual(recherche.option.remarques, [])
        self.assertEqual(recherche.option.trajet["date_des_horaires"], "2027-03-01")
        self.assertEqual(faux_appel.call_count, 2)  # le jour demandé, puis la date de référence

    def test_horaires_publies_en_partie(self):
        # Cas réel du 2026-12-09 : à J+30, Paris-Lyon en 171 min (sans les TGV) ; à la date de référence, 141 min.
        def sources(url, corps=None, entetes=None):
            duree_min = 141 if "time=2026-12-18" in url else 171
            return {"itineraries": [itineraire(duree_min * 60, ["WALK", "HIGHSPEED_RAIL", "WALK"])]}

        self.simuler_sources(sources)
        recherche = transitous.chercher("train", PARIS, LYON, "contact@exemple.fr", "2027-01-08")
        self.assertEqual(recherche.situation, transitous.HORAIRES_NON_PUBLIES)
        self.assertAlmostEqual(recherche.option.duree_min, 141.0)
        self.assertIn("Durée relevée le 18 décembre 2026", recherche.option.remarques[0])

    def test_un_depart_d_un_autre_jour_est_ecarte(self):
        # Cas réel du 2026-12-09 : pour le 23 janvier, Transitous renvoyait un car parti le 26.
        autre_jour = {"duration": 6000, "legs": [etape("COACH", 100, "A", "B", "2026-12-19T06:10:00Z")]}
        bon_jour = {"duration": 9000, "legs": [etape("COACH", 150, "A", "B", "2026-12-16T23:30:00Z")]}
        self.simuler_reponse({"itineraries": [autre_jour, bon_jour]})
        option = transitous.option_bus(PARIS, LYON, "contact@exemple.fr", "2026-12-16")
        self.assertAlmostEqual(option.duree_min, 150.0)

        self.simuler_reponse({"itineraries": [autre_jour]})
        self.assertIsNone(transitous.option_bus(PARIS, LYON, "contact@exemple.fr", "2026-12-17"))


if __name__ == "__main__":
    unittest.main()
